"""What career-ops really produced on 2026-11-10 (fixtures/bridge/live) against TP §4.20.4, plus an opt-in
live run (CAREER_OS_LIVE_SCAN=1) that needs Node, the vendored node_modules and the network."""

import json
import os
import shutil

import pytest
from conftest import FIXTURES

from career_os.bridge import readers
from career_os.bridge.paths import RootPaths

LIVE = FIXTURES / "bridge" / "live"


def test_live_receipt_parses_and_the_dry_run_matches_its_shape() -> None:
    real = readers.parse_receipt((LIVE / "receipt.json").read_text(encoding="utf-8"))
    dry = readers.parse_receipt((LIVE / "receipt-dry-run.json").read_text(encoding="utf-8"))
    assert real.version == readers.RECEIPT_VERSION and real.dry_run is False and dry.dry_run is True
    assert (real.scanned, real.found, real.filtered, real.added) == (2, 762, 760, 2)
    assert real.errors == [] and len(real.added_urls) == 2
    assert set(json.loads((LIVE / "receipt.json").read_text(encoding="utf-8"))) >= {
        "version", "date", "scanned", "skipped", "found", "filtered", "duplicates", "added",
        "added_urls", "errors", "unverified_zero", "dry_run",
    }  # fmt: skip


def test_live_history_columns_and_statuses() -> None:
    rows, offset = readers.read_scan_history(LIVE / "scan-history.tsv")
    assert offset == len(rows) == 10
    assert {r.status for r in rows} == {"added", "skipped_title", "skipped_location"}
    added = [r for r in rows if r.status == "added"]
    assert all(r.portal.endswith("-api") and r.fingerprint and r.normalized_company for r in added)
    assert added[0].listing_key.startswith("listing_v1_")


def test_live_portal_health_uses_reachable() -> None:
    health = readers.read_portal_health(LIVE / "portal-health.tsv")
    assert {(h.company, h.status) for h in health} == {("Anthropic", "reachable"), ("Spotify", "reachable")}


def test_live_pipeline_carries_the_years_label() -> None:
    from career_os.bridge.ingest import pipeline_years

    years = pipeline_years((LIVE / "pipeline.md").read_text(encoding="utf-8"))
    assert sorted(years.values()) == ["6+ or equivalent", "none stated"]


@pytest.mark.skipif(os.environ.get("CAREER_OS_LIVE_SCAN") != "1", reason="live network scan; opt in")
def test_live_dry_run_scan(cfg) -> None:
    from career_os.bridge import runner, writers
    from career_os.db.migrate import migrate

    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    migrate(cfg.db_path)
    paths = RootPaths.for_cfg(cfg)
    company = writers.CompanyForScan(
        "Anthropic",
        "https://job-boards.greenhouse.io/anthropic",
        api_url="https://boards-api.greenhouse.io/v1/boards/anthropic/jobs",
    )
    writers.write_portals(
        paths, [company], writers.ScanSettings([], ["Senior"], ["United States"]), ["Engineer"]
    )
    writers.write_profile(paths, "Alex Example", "Remote, US", 3, ["Engineer"])
    res = runner.run(
        cfg, cfg.db_path, "scan", ["--since", "3", "--json", "--quiet", "--dry-run"], timeout_s=300
    )
    receipt = readers.parse_receipt(res.stdout)
    assert res.exit_code == 0 and receipt.dry_run is True and receipt.scanned == 1
