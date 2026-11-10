from pathlib import Path

import pytest

from career_os.bridge import readers

FX = Path(__file__).resolve().parents[1] / "fixtures" / "bridge"


def test_scan_history_short_header_and_unescape():
    rows, n = readers.read_scan_history(FX / "scan-history-short-header.tsv")
    assert n == 3 and len(rows) == 3
    assert rows[0].company == "Acme Example" and rows[0].location == "" and rows[0].listing_key == ""
    assert rows[1].title == "=SUM(1)" and rows[1].listing_key == "key2" and rows[1].trust_score == "80"
    assert rows[2].title == "'=x"


def test_scan_history_offset_headerless_crlf_missing(tmp_path):
    assert readers.read_scan_history(tmp_path / "none.tsv") == ([], 0)
    p = tmp_path / "h.tsv"
    p.write_bytes(
        b"https://example.com/a\t2026-11-01\tp\tT\tC\tadded\r\nhttps://example.com/b\t2026-11-01\tp\tT2\tC\tadded\r\n"
    )
    rows, n = readers.read_scan_history(p)
    assert n == 2 and rows[0].url.endswith("/a") and rows[0].status == "added"  # headerless: row 0 kept
    rest, n2 = readers.read_scan_history(p, from_line=1)
    assert [r.title for r in rest] == ["T2"] and n2 == 2


def test_unescape_cell():
    u = readers.unescape_cell
    assert (
        u("'=SUM(1)") == "=SUM(1)"
        and u("''=x") == "'=x"
        and u("'hello") == "'hello"
        and u("plain") == "plain"
    )


def test_receipt_ok_and_version_check():
    r = readers.parse_receipt("stray log\n" + (FX / "receipt.json").read_text())
    assert r.added == 2 and r.added_urls == ["https://example.com/jobs/1"]
    assert r.errors[0]["company"] == "Acme Example"
    with pytest.raises(ValueError, match="version changed"):
        readers.parse_receipt('{"version":"careerops.scan.receipt@2"}')


def test_portal_health_latest_per_company():
    rows = {r.company: r.status for r in readers.read_portal_health(FX / "portal-health.tsv")}
    assert rows == {"Acme Example": "failing", "Beta Example": "ok"}


def test_liveness_text():
    lines = readers.parse_liveness((FX / "liveness.txt").read_text(encoding="utf-8"))
    assert [(x.result, x.via_api, x.url) for x in lines] == [
        ("active", True, "https://example.com/jobs/1"),
        ("expired", False, "https://example.com/jobs/2"),
        ("uncertain", False, "https://example.com/jobs/3"),
    ]
    assert lines[1].reason == "page says position filled"


def test_json_parsers():
    d = readers.parse_discover_ats(
        '{"metadata":{"n":1},"resolved":[{"name":"A"}],"unresolved":[],"blacklisted":[]}'
    )
    assert d.resolved[0]["name"] == "A" and d.pending_entries == []
    j = readers.parse_linkedin_join('{"targets":[{"company":"A"}],"totals":{"targets":1}}')
    assert j.targets and j.totals["targets"] == 1
    i = readers.parse_linkedin_import('{"added":2,"already":1,"found":3,"message":"ok"}')
    assert (i.added, i.already, i.found, i.error) == (2, 1, 3, None)
