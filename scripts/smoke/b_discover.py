"""Phase B smoke checks (implementation plan §6.4, row b_discover.py). Runs against the fake service on a temp
data folder. There is no network scan and no smoke-only endpoint: the captured scan-history.tsv is copied into
the temp career-ops root and ingested in-process, then everything is checked over HTTP and in the database.
Every row is synthetic. `check(ctx)` returns a list of plain-sentence problems."""

import shutil
import sqlite3
from pathlib import Path

FIXTURE = Path("service/tests/fixtures/bridge/live/scan-history.tsv")


def _q(db: Path, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def _overrides(db: Path) -> int:
    return _q(
        db, "SELECT COUNT(*) AS n FROM decision_log WHERE kind = 'triage' AND overridden_to IS NOT NULL"
    )[0]["n"]


def check(ctx) -> list[str]:  # noqa: ANN001
    http, problems = ctx.http, []

    def need(ok: bool, text: str) -> bool:
        if not ok:
            problems.append(text)
        return ok

    src = ctx.repo / FIXTURE
    if not need(src.is_file(), "the captured scan-history.tsv fixture is missing"):
        return problems

    # 1. Ingest the captured history in-process (the same call the scan task makes).
    from career_os.bridge.ingest import ingest_new_history_rows
    from career_os.bridge.paths import RootPaths
    from career_os.config import load_config
    from career_os.db.repo import Repo
    from career_os.rules import load_rules

    cfg = load_config()
    paths = RootPaths.for_cfg(cfg)
    shutil.copyfile(src, paths.scan_history)
    rules = load_rules(cfg.rules_dir)
    repo = Repo(ctx.db, {k: v.label for k, v in rules.lanes.lanes.items()})
    ids = ingest_new_history_rows(
        repo, paths, rules, repo.settings(), scan_run_id=None, source_label="Company board"
    )
    if not need(len(ids) > 0, "ingesting the captured scan history added no scan results"):
        return problems

    rows = _q(
        ctx.db,
        f"SELECT id, triage_group, triage_decision_id FROM scan_results WHERE id IN ({','.join('?' * len(ids))})",
        tuple(ids),
    )
    shown = [r for r in rows if r["triage_group"] != "filtered"]
    need(
        len(shown) > 0,
        "every ingested row was filtered; the fixture should include rows that pass the filters",
    )

    # 2. Every inserted row has one triage decision whose result matches its group.
    for r in rows:
        d = _q(
            ctx.db,
            "SELECT kind, subject_type, subject_id, result FROM decision_log WHERE id = ?",
            (r["triage_decision_id"],),
        )
        if not need(len(d) == 1, f"scan_results {r['id']} has no triage decision"):
            continue
        need(
            d[0]["kind"] == "triage" and d[0]["subject_id"] == r["id"],
            f"scan_results {r['id']}: the triage decision points elsewhere",
        )
        need(
            r["triage_group"] in d[0]["result"],
            f"scan_results {r['id']}: the triage decision result does not name group {r['triage_group']}",
        )

    # 3. GET /discover groups hold exactly the non-filtered rows, in the groups the decisions recorded.
    resp = http.get("/discover", params={"days": 30})
    if not need(resp.status_code == 200, f"GET /discover answered {resp.status_code}, expected 200"):
        return problems
    out = resp.json()
    by_group = {g: {x["id"] for x in out["groups"][g]} for g in ("worth", "maybe", "skip")}
    for g, got in by_group.items():
        want = {r["id"] for r in shown if r["triage_group"] == g}
        need(want <= got, f"GET /discover group {g} is missing {len(want - got)} ingested rows")
    need(
        out["filteredCount"] >= len(rows) - len(shown),
        "GET /discover filteredCount is lower than the filtered rows ingested",
    )

    # 4. Skip and restore each record an override.
    target = next((r for r in shown if r["id"] in by_group["worth"]), shown[0] if shown else None)
    if target is None:
        return problems
    rid, before = target["id"], _overrides(ctx.db)
    r1 = http.post(f"/discover/{rid}/skip", json={"reason": "smoke"})
    if need(r1.status_code == 200, f"POST /discover/{rid}/skip answered {r1.status_code}, expected 200"):
        need(r1.json()["group"] == "skip", "skip did not move the row to the skip group")
        need(_overrides(ctx.db) == before + 1, "skip did not record a triage override")
    r2 = http.post(f"/discover/{rid}/restore")
    if need(r2.status_code == 200, f"POST /discover/{rid}/restore answered {r2.status_code}, expected 200"):
        need(r2.json()["group"] in ("worth", "maybe"), "restore did not bring the row back from skip")
        need(_overrides(ctx.db) == before + 2, "restore did not record a second triage override")
    return problems
