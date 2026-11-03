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
        ({"fit.reviewBandFloor": 70}, "must be below fit.passCutoff"),
        ({"spend.monthlyCapUsd": -1}, "must be 0 or more"),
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
