import pytest

from career_os.bridge import scripts


def test_scan_args():
    a = scripts.SCRIPTS["scan"].build_args(since_days=3, verify=True, company="Acme Example")
    assert a == ["--since", "3", "--verify", "--json", "--quiet", "--company", "Acme Example"]
    assert "--verify" not in scripts.SCRIPTS["scan"].build_args(since_days=3, verify=False)


def test_liveness_never_records_and_import_reads_stdin():
    assert scripts.SCRIPTS["liveness"].build_args(file="tmp/u.txt")[0] == "--no-record"
    assert scripts.SCRIPTS["linkedin_import"].build_args() == ["--json"]


def test_registry_table():
    assert {k: (s.file, s.timeout_s) for k, s in scripts.SCRIPTS.items()} == {
        "scan": ("scan.mjs", 900),
        "fetch_jd": ("fetch-jd.mjs", 30),
        "discover_ats": ("discover-ats.mjs", 300),
        "discover_new": ("discover-new-companies.mjs", 120),
        "company_funded": ("company-funded.mjs", 300),
        "linkedin_join": ("linkedin-join.mjs", 120),
        "linkedin_import": ("linkedin-import.mjs", 60),
        "liveness": ("check-liveness.mjs", 600),
        "validate": ("validate-portals.mjs", 60),
    }
    assert "--write" not in scripts.SCRIPTS["discover_ats"].build_args(infile="tmp/x.yml")
    with pytest.raises(KeyError):
        scripts.SCRIPTS["bash"]


def test_scan_returns_none_receipt_on_fatal(cfg, monkeypatch):
    from career_os.bridge import runner
    from career_os.bridge.paths import RootPaths

    fake = runner.BridgeResult("scan", [], 1, "", "x", 1)
    monkeypatch.setattr(runner, "run", lambda *a, **k: fake)
    res, receipt = scripts.run_scan(RootPaths.for_cfg(cfg), cfg=cfg, src=None, since_days=3, verify=False)
    assert res is fake and receipt is None
