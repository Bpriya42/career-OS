"""Settings validation (plan §8 "Validation on write", §10.1a provider switching).

Each error is a plain sentence the Settings page shows as is.
"""

import math

PROVIDERS = ("anthropic", "openai")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
STEPS = ("screening", "generation")
INT_KEYS = ("fit.passCutoff", "fit.reviewBandFloor", "resume.sendThreshold", "verdict.freshPostingHours")
EDITABLE = (
    *INT_KEYS,
    "spend.monthlyCapUsd",
    *(f"{p}.{s}" for p in ("provider", "model", "effort") for s in STEPS),
)


def provider_of(model: str) -> str:
    """Claude model IDs start with `claude-`; any other ID belongs to OpenAI (§10.1a prefix check)."""
    return "anthropic" if model.startswith("claude-") else "openai"


def models_by_provider(priced: list[str]) -> dict[str, list[str]]:
    return {p: sorted(m for m in priced if provider_of(m) == p) for p in PROVIDERS}


def validate_settings(s: dict[str, str], priced: list[str]) -> list[str]:
    """Errors in the merged settings, as plain sentences; empty when valid."""
    errors: list[str] = []
    for k in INT_KEYS:
        try:
            int(s[k])
        except ValueError:
            errors.append(f"{k} must be a whole number.")
    if errors:
        return errors
    cutoff, floor = int(s["fit.passCutoff"]), int(s["fit.reviewBandFloor"])
    if not (0 <= floor < cutoff <= 100):
        errors.append("fit.reviewBandFloor must be below fit.passCutoff, both 0–100.")
    if not 0 <= int(s["resume.sendThreshold"]) <= 100:
        errors.append("resume.sendThreshold must be 0–100.")
    if int(s["verdict.freshPostingHours"]) <= 0:
        errors.append("verdict.freshPostingHours must be positive.")
    try:
        cap = float(s["spend.monthlyCapUsd"])
    except ValueError:
        errors.append("spend.monthlyCapUsd must be a number of dollars, such as 40.")
    else:
        if not math.isfinite(cap) or cap < 0:
            errors.append("spend.monthlyCapUsd must be 0 or more (0 pauses every new model call).")
    for step in STEPS:
        provider, model, effort = s[f"provider.{step}"], s[f"model.{step}"], s[f"effort.{step}"]
        if provider not in PROVIDERS:
            errors.append(f"provider.{step} must be one of {', '.join(PROVIDERS)}.")
        elif provider_of(model) != provider:
            errors.append(f"model.{step} {model} is not a {provider} model; pick a model for that provider.")
        if model not in priced:
            errors.append(f"model.{step} {model} has no price in rules/pricing.json; add it first.")
        if effort not in EFFORTS:
            errors.append(f"effort.{step} must be one of {', '.join(EFFORTS)}.")
    return errors
