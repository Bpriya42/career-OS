"""Switching provider and model per step (plan §10.1a, D21) and settings validation (§8)."""

import pytest

from career_os.domain.settings import provider_of, validate_settings

OPENAI = {"provider.screening": "openai", "model.screening": "gpt-6-luna"}


def test_get_settings_lists_priced_models_and_keys(client, monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    body = client.get("/settings").json()
    assert body["values"]["provider.screening"] == "anthropic"
    assert body["values"]["model.screening"] == "claude-haiku-5-5"
    assert "gpt-6-luna" in body["models"]["openai"] and "claude-haiku-5-5" in body["models"]["anthropic"]
    assert body["keys"] == {"anthropic": False, "openai": True}


def test_switch_screening_to_openai_and_back(client) -> None:
    body = client.patch("/settings", json=OPENAI | {"effort.screening": "low"}).json()
    assert (body["values"]["provider.screening"], body["values"]["model.screening"]) == (
        "openai",
        "gpt-6-luna",
    )
    assert body["values"]["provider.resume"] == "anthropic"  # the other groups are untouched
    body = client.patch(
        "/settings", json={"provider.screening": "anthropic", "model.screening": "claude-haiku-5-5"}
    )
    assert body.json()["values"]["provider.screening"] == "anthropic"


@pytest.mark.parametrize(
    ("patch", "message"),
    [
        ({"provider.screening": "openai"}, "is not a openai model"),  # model still a Claude ID
        ({"model.screening": "gpt-6-luna"}, "is not a anthropic model"),
        ({"provider.screening": "openai", "model.screening": "gpt-unpriced"}, "has no price"),
        ({"provider.screening": "gemini"}, "must be one of anthropic, openai."),
        ({"effort.screening": "extreme"}, "effort.screening must be one of"),
        ({"fit.reviewBandFloor": 80}, "must be below fit.passCutoff"),
        ({"spend.monthlyCapUsd": -1}, "must be 0 or more"),
        ({"spend.monthlyCapUsd": "nan"}, "must be 0 or more"),
        ({"spend.monthlyCapUsd": "forty"}, "must be a number of dollars, such as 40."),
        ({"fit.passCutoff": "high"}, "fit.passCutoff must be a whole number."),
        ({"resume.sendThreshold": 101}, "resume.sendThreshold must be 0–100."),
        ({"verdict.freshPostingHours": 0}, "verdict.freshPostingHours must be positive."),
        ({"provider.kit": "fake", "model.kit": "fake"}, "must be one of anthropic, openai."),  # needs env
        ({"obs.payloadRetentionDays": 0}, "obs.payloadRetentionDays must be 1–3650."),
        ({"obs.logMaxMb": 1001}, "obs.logMaxMb must be 1–1000."),
        ({"obs.maxDiskMb": 49}, "obs.maxDiskMb must be 50–100000."),
        ({"insights.minGroupSize": 0}, "insights.minGroupSize must be 1–1000."),
        ({"dev.enabled": "yes"}, "dev.enabled must be true or false."),
        ({"twin.root": "C:/definitely/not/here"}, "twin.root must be your Twin folder"),
        ({"model.audit": "claude-unpriced-1"}, "has no price"),
        ({"nope": "x"}, "unknown setting: nope"),
    ],
)
def test_invalid_changes_are_rejected_and_nothing_is_saved(client, patch, message) -> None:
    r = client.patch("/settings", json=patch)
    assert r.status_code == 422 and message in r.json()["detail"]
    assert client.get("/settings").json()["values"]["provider.screening"] == "anthropic"


def test_provider_of() -> None:
    assert provider_of("claude-haiku-5-5") == "anthropic"
    assert provider_of("gpt-6-luna") == "openai"


def test_defaults_are_valid(repo, rules) -> None:
    repo.ensure_default_settings(rules)
    assert validate_settings(repo.settings(), list(rules.pricing.models)) == []


def test_health_reports_both_keys(client) -> None:
    body = client.get("/health").json()
    assert body["apiKey"] is False and body["openaiKey"] is False


def test_thresholds_take_effect_without_a_restart(client) -> None:
    """Meta (and every run, which reads the settings table per run) sees a change at once."""
    body = client.patch(
        "/settings",
        json={
            "fit.passCutoff": 80,
            "fit.reviewBandFloor": 60,
            "resume.sendThreshold": 88,
            "verdict.freshPostingHours": 48,
        },
    ).json()
    assert body["values"]["fit.passCutoff"] == "80"
    assert client.get("/meta").json()["thresholds"] == {
        "passCutoff": 80,
        "reviewBandFloor": 60,
        "sendThreshold": 88,
        "freshPostingHours": 48,
    }


def test_two_errors_are_reported_together_as_sentences(client) -> None:
    r = client.patch("/settings", json={"resume.sendThreshold": 101, "spend.monthlyCapUsd": -5})
    assert r.json()["detail"] == (
        "resume.sendThreshold must be 0–100."
        " spend.monthlyCapUsd must be 0 or more (0 pauses every new model call)."
    )


def test_six_groups_with_fresh_install_defaults(client) -> None:
    v = client.get("/settings").json()["values"]
    for group in ("screening", "research", "kit", "resume", "audit", "outreach"):
        assert v[f"provider.{group}"] == "anthropic"
    assert [v[f"model.{g}"] for g in ("screening", "research", "kit", "outreach")] == ["claude-haiku-5-5"] * 4
    assert [v[f"model.{g}"] for g in ("resume", "audit")] == ["claude-opus-5-5"] * 2
    assert [v[f"effort.{g}"] for g in ("screening", "research", "kit", "resume", "audit", "outreach")] == [
        "low", "medium", "medium", "high", "high", "low"
    ]  # fmt: skip
    assert v["spend.monthlyCapUsd"] == "15"
    assert not [k for k in v if k.endswith(".generation")]
    assert v["twin.gitCommit"] == "true" and v["dev.enabled"] == "false" and v["obs.maxDiskMb"] == "500"


def test_fake_provider_needs_the_env_flag(client, monkeypatch) -> None:
    monkeypatch.delenv("CAREER_OS_ALLOW_FAKE", raising=False)
    assert "fake" not in client.get("/settings").json()["models"]
    patch = {"provider.kit": "fake", "model.kit": "fake"}
    assert client.patch("/settings", json=patch).status_code == 422
    monkeypatch.setenv("CAREER_OS_ALLOW_FAKE", "1")
    assert client.get("/settings").json()["models"]["fake"] == ["fake"]
    body = client.patch("/settings", json=patch).json()
    assert (body["values"]["provider.kit"], body["values"]["model.kit"]) == ("fake", "fake")


def test_twin_root_must_hold_the_master_resume(client, tmp_path) -> None:
    assert client.patch("/settings", json={"twin.root": ""}).status_code == 200  # empty is allowed
    assert client.patch("/settings", json={"twin.root": str(tmp_path)}).status_code == 422
    (tmp_path / "02_Resume_System").mkdir()
    (tmp_path / "02_Resume_System" / "Master_Resume.md").write_text("x", encoding="utf-8")
    assert client.patch("/settings", json={"twin.root": str(tmp_path)}).status_code == 200


def test_spend_leaves_cap_blocked_calls_out(client) -> None:
    from dataclasses import replace
    from datetime import UTC, datetime

    from career_os.db.repos.obs import ObsRepo
    from career_os.obs.trace import LlmCallRow

    repo = ObsRepo(client.app.state.repo)
    at = datetime.now(UTC).isoformat()
    row = LlmCallRow(
        "u1", None, None, "anthropic", "m", None, None, "sent_step", "1", "h", 1, 1, 0, 0, 0, 0.01, 1,
        "ok", None, 0, None, None, None, None, "t.json.gz", at,
    )  # fmt: skip
    repo.insert_llm_call(row)
    repo.insert_llm_call(
        replace(row, call_uid="u2", prompt_id="blocked_step", status="cap_blocked", cost_usd=0.0)
    )
    spend = client.get("/spend").json()
    assert spend["calls"] == 1
    assert [r["step"] for r in spend["byStep"]] == ["sent_step"]
