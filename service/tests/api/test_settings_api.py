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
    assert body["values"]["provider.generation"] == "anthropic"  # the other step is untouched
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
        ({"provider.screening": "gemini"}, "must be one of anthropic, openai"),
        ({"effort.screening": "extreme"}, "effort.screening must be one of"),
        ({"fit.reviewBandFloor": 80}, "must be below fit.passCutoff"),
        ({"spend.monthlyCapUsd": -1}, "must be 0 or more"),
        ({"spend.monthlyCapUsd": "nan"}, "must be 0 or more"),
        ({"spend.monthlyCapUsd": "forty"}, "must be a number of dollars, such as 40."),
        ({"fit.passCutoff": "high"}, "fit.passCutoff must be a whole number."),
        ({"resume.sendThreshold": 101}, "resume.sendThreshold must be 0–100."),
        ({"verdict.freshPostingHours": 0}, "verdict.freshPostingHours must be positive."),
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
