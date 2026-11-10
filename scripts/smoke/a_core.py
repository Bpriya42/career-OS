"""Phase A smoke checks (implementation plan §6.4, row a_core.py). Runs against the fake service on a temp data
folder; every posting, name and line here is synthetic. `check(ctx)` returns a list of plain-sentence problems."""

import sqlite3
from pathlib import Path

POSTING = {
    "title": "Smoke Python Engineer",
    "company": "Smoketest Labs",
    "location": "Boston, MA",
    # The fake screening reply quotes these lines, so they must appear in the posting verbatim.
    "jdText": (
        "Location: Boston, MA (hybrid)\n"
        "\n"
        "Requirements\n"
        "- 0-2 years of experience building software in Python\n"
        "- Experience with retrieval-augmented generation (RAG) or agent frameworks\n"
        "- Experience evaluating LLM systems\n"
        "- Kubernetes\n"
        "- Must be authorized to work in the United States.\n"
    ),
    "source": "manual",
}
INVENTED = "Led a 40-person team that rebuilt the Smoketest billing platform in Rust."
NEW_FACT = "I built an internal Smoketest dashboard that tracks twelve weekly metrics for my team."


def _q(db: Path, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def check(ctx) -> list[str]:  # noqa: ANN001
    http, problems = ctx.http, []

    def need(ok: bool, text: str) -> bool:
        if not ok:
            problems.append(text)
        return ok

    r = http.post("/jobs", json=POSTING)
    if not need(r.status_code == 201, f"POST /jobs answered {r.status_code}, expected 201"):
        return problems
    job_id = r.json()["job"]["id"]
    job = f"/jobs/{job_id}"
    try:
        ctx.wait_for(job, lambda d: d["job"]["processingStatus"] == "ready", timeout_s=120)
    except TimeoutError as e:
        status = http.get(job).json()["job"]
        return problems + [
            f"{e} (status {status.get('processingStatus')}, column {status.get('column')}, {status.get('statusDetail')}, {status.get('reviewReasons')})"
        ]

    prov = http.get(f"{job}/resume/provenance")
    if not need(prov.status_code == 200 and bool(prov.json()["lines"]), "provenance has no resume lines"):
        return problems
    version = prov.json()["version"]

    # Invent a line: provenance shows no_source and the PDF download is blocked.
    tex = http.get(f"{job}/artifacts/tex").text
    marker = "\\end{itemize}"
    edited = tex.replace(marker, f"  \\item {INVENTED}\n{marker}", 1)
    put = http.put(f"{job}/resume", json={"tex": edited, "baseVersion": version})
    if not need(
        put.status_code == 200, f"PUT /jobs/{{id}}/resume answered {put.status_code}: {put.text[:200]}"
    ):
        return problems
    prov = http.get(f"{job}/resume/provenance").json()
    red = [ln for ln in prov["lines"] if ln["class"] == "no_source"]
    need(
        bool(red) and prov["downloadBlocked"],
        "an invented line did not show as no_source with the download blocked",
    )
    blocked = http.get(f"{job}/artifacts/pdf")
    need(
        blocked.status_code == 409 and "truth_blocked" in blocked.text,
        f"pdf download with an unsourced line answered {blocked.status_code}, expected 409 truth_blocked",
    )
    if not red:
        return problems

    # Contest with "Something new" and confirm: the Twin gets the fact, the line gets a source.
    c = http.post(
        f"{job}/contests",
        json={"lineNo": red[0]["lineNo"], "whatYouDid": NEW_FACT, "where": "new"},
    )
    if need(c.status_code == 200, f"contest answered {c.status_code}: {c.text[:200]}"):
        conf = http.post(f"/contests/{c.json()['id']}/confirm", json={})
        need(conf.status_code == 200, f"contest confirm answered {conf.status_code}: {conf.text[:200]}")
    ok_pdf = http.get(f"{job}/artifacts/pdf")
    need(
        ok_pdf.status_code == 200,
        f"pdf download after the contest answered {ok_pdf.status_code}, expected 200",
    )

    # The fake provider is priced at $0, so price the estimate with a real model's rate card (no call is made).
    groups = ("screening", "research", "kit", "resume", "audit", "outreach")
    before = http.get("/settings").json()
    keep = {f"{k}.{g}": before["values"][f"{k}.{g}"] for g in groups for k in ("provider", "model")}
    http.patch(
        "/settings",
        json={
            f"{k}.{g}": v
            for g in groups
            for k, v in (("provider", "anthropic"), ("model", "claude-haiku-5-5"))
        },
    )
    est = http.get("/estimate", params={"action": "tailor"})
    http.patch("/settings", json=keep)
    need(
        est.status_code == 200 and est.json()["usd"] > 0, "GET /estimate?action=tailor did not return usd > 0"
    )
    need(est.status_code == 200 and bool(est.json().get("basis")), "GET /estimate?action=tailor has no basis")

    # Observability rows this flow must leave behind.
    since = ctx.started_at
    decisions = _q(ctx.db, "SELECT kind FROM decision_log WHERE at >= ? AND subject_id = ?", (since, job_id))
    need(any(d["kind"] == "routing" for d in decisions), "no routing decision was recorded for the job")
    kinds = {r["kind"] for r in _q(ctx.db, "SELECT kind FROM feedback_events WHERE at >= ?", (since,))}
    for want in ("resume_score", "truth_fail", "edited", "gap_contested"):
        need(want in kinds, f"no {want} feedback event was recorded")
    spans = {
        (r["source"], r["kind"])
        for r in _q(
            ctx.db, "SELECT source, kind FROM pipeline_events WHERE at >= ? AND status = 'ok'", (since,)
        )
    }
    for want in (("worker", "screening"), ("worker", "generation")):
        need(want in spans, f"no finished {want[0]}.{want[1]} span was recorded")
    writes = _q(
        ctx.db,
        "SELECT 1 FROM pipeline_events WHERE at >= ? AND source = 'twin' AND kind = 'write'"
        " AND status = 'ok'",
        (since,),
    )
    need(len(writes) == 1, f"expected one twin.write event, found {len(writes)}")
    changes = _q(ctx.db, "SELECT 1 FROM twin_changes WHERE job_id = ?", (job_id,))
    need(len(changes) >= 1, "no twin_changes row was recorded for the contest")

    st = http.get("/status")
    need(
        st.status_code == 200 and st.json()["agent"]["state"] == "idle",
        f"GET /status agent is not idle at the end ({st.json()['agent']['state'] if st.status_code == 200 else st.status_code})",
    )
    return problems
