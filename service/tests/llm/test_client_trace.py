"""Every provider call leaves one llm_calls row and one redacted payload (TP ADR-0029)."""

import gzip
import json

import pytest
from pydantic import BaseModel, ValidationError

from career_os.db.connection import connect
from career_os.llm.client import (
    ApiKeyMissing,
    Llm,
    LlmError,
    ModelRefused,
    ProviderUnavailable,
    SpendCapReached,
    Subject,
)
from career_os.llm.providers.base import Usage
from career_os.prompts.screening import PROMPT

SECRET = "sk-ant-ABCDEFGHIJKLMNOP"


class Out(BaseModel):
    ok: bool = True


class Seq:
    """Raises or returns each queued item in turn."""

    name = "anthropic"

    def __init__(self, *items):
        self.items, self.calls = list(items), 0

    def structured(self, **kw):
        self.calls += 1
        item = self.items.pop(0)
        if isinstance(item, Exception):
            raise item
        return item, Usage(1000, 200), "end_turn"


@pytest.fixture
def setup(repo, rules, cfg):
    repo.ensure_default_settings(rules)
    slept: list[float] = []

    def make(*items):
        llm = Llm(repo, rules.pricing, repo.settings, sleep=slept.append)
        llm._providers["anthropic"] = Seq(*items)
        return llm

    return make, slept


def ask(llm, user="u"):
    return llm.structured(
        group="screening",
        prompt=PROMPT,
        subject=Subject("job", 7),
        run_uid="abc123",
        pipeline_run_id=None,
        twin_hashes={"a.md": "h1"},
        system_text="sys",
        user=user,
        schema=Out,
    )


def rows(repo):
    with connect(repo.db_path) as c:
        return [dict(r) for r in c.execute("SELECT * FROM llm_calls ORDER BY id")]


def test_ok_call_fills_every_column(repo, setup) -> None:
    make, _ = setup
    traced = ask(make(Out()), user=f"my key is {SECRET}")
    (row,) = rows(repo)
    assert traced.llm_call_id == row["id"] and traced.value == Out()
    assert (row["prompt_id"], row["prompt_version"], row["prompt_hash"]) == ("screening", "1", PROMPT.hash)
    assert (row["run_uid"], row["settings_group"], row["effort"], row["status"]) == (
        "abc123",
        "screening",
        "low",
        "ok",
    )
    assert (row["subject_type"], row["subject_id"], row["retries"], row["stop_reason"]) == (
        "job",
        7,
        0,
        "end_turn",
    )
    assert row["latency_ms"] is not None and row["call_uid"] and row["purpose"] == "screening"
    assert json.loads(row["twin_hashes"]) == {"a.md": "h1"}
    with gzip.open(repo.db_path.parent / row["payload_path"], "rt", encoding="utf-8") as f:
        text = f.read()
    payload = json.loads(text)
    assert payload["response"] == {"ok": True} and payload["schema"] == "Out" and payload["system"] == "sys"
    assert SECRET not in text and "[redacted]" in payload["user"]
    with connect(repo.db_path) as c:
        pv = c.execute("SELECT hash FROM prompt_versions WHERE prompt_id = 'screening'").fetchone()
    assert pv["hash"] == PROMPT.hash


def test_529_twice_then_ok_retries_with_backoff(repo, setup) -> None:
    make, slept = setup
    err = ProviderUnavailable("Anthropic error 529: overloaded")
    ask(make(err, err, Out()))
    assert slept == [2.0, 8.0]
    (row,) = rows(repo)
    assert (row["retries"], row["status"]) == (2, "ok")


def test_third_failure_is_recorded_and_raised(repo, setup) -> None:
    make, slept = setup
    err = ProviderUnavailable("Anthropic error 503: overloaded")
    with pytest.raises(ProviderUnavailable):
        ask(make(err, err, err))
    (row,) = rows(repo)
    assert (row["status"], row["retries"], slept) == ("error", 2, [2.0, 8.0])


def test_400_is_not_retried(repo, setup) -> None:
    make, slept = setup
    llm = make(ProviderUnavailable("Anthropic error 400: invalid request"))
    with pytest.raises(ProviderUnavailable):
        ask(llm)
    (row,) = rows(repo)
    assert (row["status"], row["retries"], slept, llm._providers["anthropic"].calls) == ("error", 0, [], 1)
    assert "400" in row["error"]


def test_error_text_is_redacted(repo, setup) -> None:
    make, _ = setup
    with pytest.raises(LlmError):
        ask(make(LlmError(f"bad {SECRET}")))
    assert SECRET not in rows(repo)[0]["error"]


def test_refusal_row(repo, setup) -> None:
    make, _ = setup
    with pytest.raises(ModelRefused):
        ask(make(ModelRefused("model declined (x)", Usage(10, 1))))
    (row,) = rows(repo)
    assert (row["status"], row["input_tokens"]) == ("refused", 10) and row["cost_usd"] > 0


def test_schema_error_row(repo, setup) -> None:
    make, _ = setup
    with pytest.raises(ValidationError) as caught:
        Out.model_validate({"ok": "not a bool"})
    with pytest.raises(LlmError, match="did not match schema"):
        ask(make(caught.value))
    assert rows(repo)[0]["status"] == "schema_error"


def test_cap_blocked_row_costs_nothing(repo, rules, cfg) -> None:
    repo.ensure_default_settings(rules)
    llm = Llm(repo, rules.pricing, lambda: repo.settings() | {"spend.monthlyCapUsd": "0"})
    llm._providers["anthropic"] = Seq(Out())
    with pytest.raises(SpendCapReached):
        ask(llm)
    (row,) = rows(repo)
    assert (row["status"], row["cost_usd"], row["input_tokens"]) == ("cap_blocked", 0, 0)
    assert llm._providers["anthropic"].calls == 0


def test_missing_key_leaves_no_row(repo, setup) -> None:
    make, _ = setup
    with pytest.raises(ApiKeyMissing):
        ask(make(ApiKeyMissing("API key not set (ANTHROPIC_API_KEY)")))
    assert rows(repo) == []


def test_prompt_hash_drift_emits_event(repo, setup) -> None:
    make, _ = setup
    with connect(repo.db_path) as c:
        c.execute(
            "INSERT INTO prompt_versions (prompt_id, version, hash, first_used_at)"
            " VALUES ('screening', '1', 'old', 't')"
        )
    ask(make(Out()))
    with connect(repo.db_path) as c:
        ev = c.execute("SELECT kind, status, detail FROM pipeline_events").fetchall()
    assert [(e["kind"], e["status"]) for e in ev] == [("prompt_hash_drift", "failed")]
    assert json.loads(ev[0]["detail"])["storedHash"] == "old"
