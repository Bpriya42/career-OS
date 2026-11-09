"""common_observability() finds one bad row per check (implementation plan §6.4).

Run: uv run --project service pytest scripts/smoke -q
"""

import gzip
import json
import sqlite3
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "service/src"))

from career_os.db.migrate import migrate  # noqa: E402

from scripts.smoke.run import Ctx, common_observability  # noqa: E402

TOKEN = "unit-token-TESTKEY-0000000000"
SECRET = "sk-ant-SMOKETEST000000000000"
START = "2026-01-01T00:00:00+00:00"
AT = "2026-01-01T00:00:05+00:00"


@pytest.fixture
def env(tmp_path: Path):
    data = tmp_path / "data"
    data.mkdir()
    db = data / "career-os.sqlite"
    migrate(db)
    lock = tmp_path / "registry.lock.json"
    lock.write_text(json.dumps({"resume": {"version": "1", "hash": "abc123"}}), encoding="utf-8")
    repo = tmp_path / "repo"
    (repo / "service/src").mkdir(parents=True)
    ctx = Ctx(
        base="", token=TOKEN, data_dir=data, db=db, started_at=START, repo=repo, lock=lock, secrets=(SECRET,)
    )
    con = sqlite3.connect(db)
    con.execute(
        "INSERT INTO prompt_versions (prompt_id, version, hash, first_used_at) VALUES ('resume','1','abc123',?)",
        (AT,),
    )
    con.commit()
    yield ctx, con
    con.close()


def payload(ctx: Ctx, name: str, text: str) -> str:
    rel = f"traces/{name}.json.gz"
    path = ctx.data_dir / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(text)
    return rel


def call(con, ctx, **over) -> int:
    row = {
        "provider": "fake",
        "model": "fake",
        "purpose": "resume",
        "input_tokens": 1,
        "output_tokens": 1,
        "cost_usd": 0.0,
        "at": AT,
        "prompt_id": "resume",
        "prompt_version": "1",
        "prompt_hash": "abc123",
        "run_uid": "r1",
        "settings_group": "resume",
        "status": "ok",
        "latency_ms": 5,
        "payload_path": payload(ctx, f"p{con.execute('SELECT COUNT(*) FROM llm_calls').fetchone()[0]}", "{}"),
    } | over
    cur = con.execute(
        f"INSERT INTO llm_calls ({','.join(row)}) VALUES ({','.join('?' * len(row))})", tuple(row.values())
    )
    con.commit()
    return cur.lastrowid


def test_clean_run_has_no_problems(env):
    ctx, con = env
    call(con, ctx)
    call(con, ctx, status="cap_blocked", latency_ms=None, payload_path=None)
    con.execute(
        "INSERT INTO pipeline_events (source, kind, status, at) VALUES ('worker','screening','started',?)",
        (AT,),
    )
    con.execute(
        "INSERT INTO pipeline_events (source, kind, status, at) VALUES ('worker','screening','ok',?)", (AT,)
    )
    con.execute(
        "INSERT INTO decision_log (kind, inputs, inputs_hash, rule_ref, result, result_key, at)"
        " VALUES ('routing','{}','h','routing@1','{}','k',?)",
        (AT,),
    )
    con.commit()
    assert common_observability(ctx) == []


def test_rows_before_the_run_are_ignored(env):
    ctx, con = env
    call(con, ctx, at="2025-12-31T00:00:00+00:00", prompt_id=None)
    assert common_observability(ctx) == []


def test_untraced_call(env):
    ctx, con = env
    i = call(con, ctx, prompt_id=None, run_uid=None)
    out = common_observability(ctx)
    assert f"llm_calls {i}: prompt_id is NULL" in out and f"llm_calls {i}: run_uid is NULL" in out


def test_missing_latency_and_payload_unless_cap_blocked(env):
    ctx, con = env
    i = call(con, ctx, latency_ms=None, payload_path=None)
    out = common_observability(ctx)
    assert f"llm_calls {i}: latency_ms is NULL" in out and f"llm_calls {i}: payload_path is NULL" in out


def test_legacy_version(env):
    ctx, con = env
    i = call(con, ctx, prompt_version="legacy")
    assert f"llm_calls {i}: prompt_version is 'legacy'" in common_observability(ctx)


def test_version_not_in_lock_and_hash_mismatch(env):
    ctx, con = env
    a = call(con, ctx, prompt_version="9")
    b = call(con, ctx, prompt_hash="zzz")
    out = " | ".join(common_observability(ctx))
    assert f"llm_calls {a}: resume@9 is not in registry.lock.json" in out
    assert f"llm_calls {b}: prompt_hash for resume@1 differs from the lock" in out


def test_prompt_versions_row_missing(env):
    ctx, con = env
    con.execute("DELETE FROM prompt_versions")
    con.commit()
    call(con, ctx)
    assert "prompt_versions: resume@1 was used but has no row" in common_observability(ctx)


def test_payload_missing_and_unredacted(env):
    ctx, con = env
    a = call(con, ctx, payload_path="traces/nope.json.gz")
    b = call(con, ctx)
    # overwrite b's payload with one that holds a smoke secret
    rel = con.execute("SELECT payload_path FROM llm_calls WHERE id=?", (b,)).fetchone()[0]
    with gzip.open(ctx.data_dir / rel, "wt", encoding="utf-8") as f:
        f.write(f'{{"key": "{SECRET}"}}')
    out = common_observability(ctx)
    assert f"llm_calls {a}: payload file is missing" in out
    assert f"llm_calls {b}: a secret appears in its payload file" in out
    assert not any(SECRET in p for p in out)


def test_decision_without_rule_version(env):
    ctx, con = env
    con.execute(
        "INSERT INTO decision_log (kind, inputs, inputs_hash, rule_ref, result, result_key, at)"
        " VALUES ('routing','{}','h','routing','{}','k',?)",
        (AT,),
    )
    con.commit()
    assert any("rule_ref has no '@' version" in p for p in common_observability(ctx))


def test_dangling_feedback_links(env):
    ctx, con = env
    con.execute("INSERT INTO feedback_events (kind, llm_call_id, at) VALUES ('accepted', 9999, ?)", (AT,))
    con.execute("INSERT INTO feedback_events (kind, decision_id, at) VALUES ('outcome', 9999, ?)", (AT,))
    con.commit()
    out = common_observability(ctx)
    assert any("llm_call_id does not exist" in p for p in out)
    assert any("decision_id does not exist" in p for p in out)


def test_span_that_never_ends(env):
    ctx, con = env
    con.execute(
        "INSERT INTO pipeline_events (source, kind, status, subject_id, at) VALUES ('worker','generation','started',3,?)",
        (AT,),
    )
    con.commit()
    assert any("worker.generation" in p and "never ended" in p for p in common_observability(ctx))


def test_bad_log_lines(env):
    ctx, _ = env
    logs = ctx.data_dir / "logs"
    logs.mkdir()
    (logs / "2026-01-01.jsonl").write_text(f'{{"ok": 1}}\nnot json\n{{"msg": "{TOKEN}"}}\n', encoding="utf-8")
    out = common_observability(ctx)
    assert "2026-01-01.jsonl line 2: not JSON" in out
    assert "2026-01-01.jsonl line 3: a secret appears in the log" in out
    assert not any(TOKEN in p for p in out)


def test_nothing_sent_scan(env):
    ctx, _ = env
    (ctx.repo / "service/src/mailer.py").write_text("import smtplib\n", encoding="utf-8")
    apply_dir = ctx.repo / "extension/src/content/apply"
    apply_dir.mkdir(parents=True)
    (apply_dir / "fill.ts").write_text("btn.click();\n", encoding="utf-8")
    (apply_dir / "submitGuard.test.ts").write_text("btn.click();\n", encoding="utf-8")
    out = common_observability(ctx)
    assert "service/src/mailer.py: contains 'smtplib'" in out
    assert "extension/src/content/apply/fill.ts: contains '.click()'" in out
    assert not any("submitGuard" in p for p in out)
