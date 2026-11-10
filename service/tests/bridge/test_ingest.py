"""Ingest of scan-history rows (captured live fixture: 2 added rows, 8 skipped_* rows)."""

import json
import shutil

import pytest
from conftest import FIXTURES

from career_os.bridge import ingest
from career_os.bridge.paths import RootPaths
from career_os.db.connection import connect

LIVE = FIXTURES / "bridge" / "live"


@pytest.fixture
def paths(cfg) -> RootPaths:
    p = RootPaths.for_cfg(cfg)
    shutil.copyfile(LIVE / "scan-history.tsv", p.scan_history)
    shutil.copyfile(LIVE / "pipeline.md", p.pipeline)
    return p


@pytest.fixture
def settings(repo, rules) -> dict[str, str]:
    repo.ensure_default_settings(rules)
    repo.update_settings({"scan.locations": '["San Francisco"]', "scan.yearsOfExperience": "3"})
    return repo.settings()


def rows(cfg, where="1=1"):
    with connect(cfg.db_path) as c:
        return c.execute(f"SELECT * FROM scan_results WHERE {where} ORDER BY id").fetchall()


def test_inserts_each_row_once_and_advances_the_cursor(cfg, repo, rules, paths, settings) -> None:
    ids = ingest.ingest_new_history_rows(
        repo, paths, rules, settings, scan_run_id=None, source_label="Company board"
    )
    assert len(ids) == 10
    assert repo.settings()["bridge.scanHistoryOffset"] == "10"
    by_group = {}
    for r in rows(cfg):
        by_group.setdefault(r["triage_group"], []).append(r["co_status"])
    assert sorted(by_group) == ["filtered", "maybe", "worth"]
    assert len(by_group["filtered"]) == 8 and all(s.startswith("skipped_") for s in by_group["filtered"])
    # a second ingest finds nothing new
    again = ingest.ingest_new_history_rows(
        repo, paths, rules, repo.settings(), scan_run_id=None, source_label="Company board"
    )
    assert again == [] and len(rows(cfg)) == 10


def test_above_band_comes_from_the_pipeline_years_label(cfg, repo, rules, paths, settings) -> None:
    ingest.ingest_new_history_rows(repo, paths, rules, settings, scan_run_id=None, source_label="x")
    discovery = rows(cfg, "title LIKE '%Discovery%'")[0]
    cyber = rows(cfg, "title LIKE '%Cybersecurity%'")[0]
    assert json.loads(discovery["signals"]) == {
        "warmCount": 0,
        "repostCount": 0,
        "aboveBand": True,
        "triggerContactIds": [],
    }
    assert json.loads(cyber["signals"])["aboveBand"] is False
    assert (discovery["triage_group"], cyber["triage_group"]) == ("maybe", "worth")


def test_filtered_rows_are_kept_without_a_decision(cfg, repo, rules, paths, settings) -> None:
    ingest.ingest_new_history_rows(repo, paths, rules, settings, scan_run_id=None, source_label="x")
    filtered = rows(cfg, "triage_group = 'filtered'")
    assert filtered and all(r["triage_decision_id"] is None for r in filtered)
    with connect(cfg.db_path) as c:
        n = c.execute("SELECT COUNT(*) FROM decision_log WHERE kind = 'triage'").fetchone()[0]
    assert n == 2  # one D:triage per triaged row, none for filtered rows


def test_each_triaged_row_records_a_decision(cfg, repo, rules, paths, settings) -> None:
    ingest.ingest_new_history_rows(repo, paths, rules, settings, scan_run_id=None, source_label="x")
    with connect(cfg.db_path) as c:
        decisions = c.execute("SELECT * FROM decision_log WHERE kind = 'triage' ORDER BY id").fetchall()
    assert len(decisions) == 2
    for d in decisions:
        assert d["subject_type"] == "scan_result" and d["rule_ref"].startswith("lanes.json@")
        inp = json.loads(d["inputs"])
        assert set(inp["settings"]) == {"titlesExclude", "locations", "aboveBand"}
        assert d["result_key"] in ("worth", "maybe")
        (res,) = rows(cfg, f"id = {d['subject_id']}")
        assert res["triage_decision_id"] == d["id"] and res["triage_group"] == d["result_key"]


def test_company_id_matches_the_tracked_company(cfg, repo, rules, paths, settings) -> None:
    with connect(cfg.db_path) as c:
        c.execute(
            "INSERT INTO companies (name, name_norm, created_at, updated_at)"
            " VALUES ('Anthropic', 'anthropic', 'n', 'n')"
        )
        c.commit()
        cid = c.execute("SELECT id FROM companies").fetchone()[0]
    ingest.ingest_new_history_rows(repo, paths, rules, settings, scan_run_id=None, source_label="x")
    assert {r["company_id"] for r in rows(cfg, "co_status = 'added'")} == {cid}


def test_known_urls_are_skipped_even_with_a_reset_cursor(cfg, repo, rules, paths, settings) -> None:
    ingest.ingest_new_history_rows(repo, paths, rules, settings, scan_run_id=None, source_label="x")
    repo.update_settings({"bridge.scanHistoryOffset": "0"})
    assert (
        ingest.ingest_new_history_rows(
            repo, paths, rules, repo.settings(), scan_run_id=None, source_label="x"
        )
        == []
    )
    assert len(rows(cfg)) == 10 and repo.settings()["bridge.scanHistoryOffset"] == "10"


def test_after_scan_hook_gets_the_new_ids(cfg, repo, rules, paths, settings, monkeypatch) -> None:
    seen = []
    monkeypatch.setattr("career_os.worker.hooks.after_scan", lambda src, ids: seen.append(ids))
    ids = ingest.ingest_new_history_rows(repo, paths, rules, settings, scan_run_id=None, source_label="x")
    assert seen == [ids]


def test_repost_count_is_stored(cfg, repo, rules, paths, settings) -> None:
    lines = paths.scan_history.read_bytes().decode("utf-8").splitlines()
    cyber = next(ln for ln in lines if "Cybersecurity" in ln).split("\t")
    cyber[0] = cyber[0] + "-v2"  # the same posting (fingerprint) under a new URL, a day later
    cyber[1] = "2026-11-11"
    paths.scan_history.write_bytes(("\r\n".join([*lines, "\t".join(cyber)]) + "\r\n").encode("utf-8"))
    ingest.ingest_new_history_rows(repo, paths, rules, settings, scan_run_id=None, source_label="x")
    counts = {r["url"]: json.loads(r["signals"])["repostCount"] for r in rows(cfg, "co_status = 'added'")}
    assert sorted(counts.values()) == [0, 0, 1]


def test_years_label_parsing() -> None:
    assert ingest.above_band("6+ or equivalent", "3") is True
    assert ingest.above_band("3-5", "3") is False
    assert ingest.above_band("4", "3") is False  # one year of stretch
    assert ingest.above_band("none stated", "3") is False
    assert ingest.above_band("6+", "") is False
