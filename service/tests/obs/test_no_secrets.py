"""Secrets never reach logs or traces (TP ADR-0034).

Runs one fake-provider screening and generation, one failing model call and one failing request with the
test keys in the environment, in the posting text and in an error message, then greps every file under the
test's data/logs and data/traces (decompressed) for those values and the service token.

The bridge half of the ADR test (a fake node script) lands with the bridge work package.
"""

import gzip
import logging
from pathlib import Path

import pytest
from conftest import TOKEN
from worker import gen_data as d
from worker.obs_helpers import new_job

from career_os.db.connection import connect
from career_os.domain.settings import GROUPS
from career_os.llm.client import Llm, ProviderUnavailable, Subject
from career_os.obs import logging as ol
from career_os.prompts.screening import PROMPT
from career_os.worker.generate import run_generation
from career_os.worker.screen import run_screening

ANTHROPIC = "sk-ant-TESTKEY000000000000"
OPENAI = "sk-TESTKEY0000000000000000"
SECRETS = (ANTHROPIC, OPENAI, TOKEN)


@pytest.fixture(autouse=True)
def _logging():
    ol.reset_for_tests()
    yield
    ol.reset_for_tests()


def everything_written(data_dir: Path) -> tuple[str, int, int]:
    """All text under data/logs and data/traces, plus how many log lines and trace files there were."""
    text, lines, traces = [], 0, 0
    for p in sorted((data_dir / "logs").glob("*.jsonl")):
        body = p.read_text(encoding="utf-8")
        text.append(body)
        lines += len(body.splitlines())
    for p in sorted((data_dir / "traces").rglob("*.json.gz")):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            text.append(f.read())
        traces += 1
    return "\n".join(text), lines, traces


def test_keys_and_token_never_appear_in_logs_or_traces(client, cfg, rules, monkeypatch) -> None:
    repo = client.app.state.repo
    monkeypatch.setenv("CAREER_OS_ALLOW_FAKE", "1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", ANTHROPIC)
    monkeypatch.setenv("OPENAI_API_KEY", OPENAI)
    ol.configure(cfg.data_dir, TOKEN)
    repo.ensure_default_settings(rules)
    repo.update_settings(
        {
            f"{k}.{g}": v
            for g in GROUPS
            for k, v in (("provider", "fake"), ("model", "fake"), ("effort", "low"))
        }
    )

    # 1. a full run whose posting text carries the secrets (they flow into the request envelope)
    leak = f"Recruiter note: {ANTHROPIC} {OPENAI} {TOKEN}\n"
    job_id = new_job(repo, jdText=d.JD + leak)
    llm = Llm(repo, rules.pricing, repo.settings)
    run_screening(cfg, rules, repo, job_id, llm=llm)
    run_generation(cfg, rules, repo, job_id, llm=llm, compiler=d.fake_compiler())
    assert repo.get_job_model(job_id).processingStatus == "ready"

    # 2. a failing model call whose error text carries the secrets
    class Leaky:
        name = "anthropic"

        def structured(self, **kw):
            raise ProviderUnavailable(f"Anthropic error 400: bad key {ANTHROPIC} {OPENAI} Bearer {TOKEN}")

    repo.update_settings({"provider.screening": "anthropic", "model.screening": "claude-haiku-5-5"})
    bad = Llm(repo, rules.pricing, repo.settings)
    bad._providers["anthropic"] = Leaky()
    with pytest.raises(ProviderUnavailable):
        bad.structured(
            group="screening",
            prompt=PROMPT,
            subject=Subject("job", job_id),
            run_uid="r1",
            system_text="s",
            user=f"u {ANTHROPIC}",
            schema=type("X", (), {"__name__": "X"}),
        )

    # 3. failing requests (bad value, unknown job), with and without the token
    assert client.patch("/settings", json={"fit.passCutoff": "x"}).status_code == 422
    assert client.get("/jobs/999999").status_code == 404
    logging.getLogger("career_os.api").warning("request failed with token %s and key %s", TOKEN, ANTHROPIC)

    text, lines, traces = everything_written(cfg.data_dir)
    assert lines > 0 and traces >= 7  # not vacuous: the run wrote logs and one payload per call
    for secret in SECRETS:
        assert secret not in text
    with connect(cfg.db_path) as c:
        errors = " ".join(r["error"] or "" for r in c.execute("SELECT error FROM llm_calls"))
        detail = " ".join(r["detail"] or "" for r in c.execute("SELECT detail FROM pipeline_events"))
    for secret in SECRETS:
        assert secret not in errors and secret not in detail
