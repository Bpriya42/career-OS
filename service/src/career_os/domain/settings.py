"""Settings validation (plan §8 "Validation on write", §10.1a provider switching).

Each error is a plain sentence the Settings page shows as is.
"""

import json
import math
import re
from pathlib import Path

PROVIDERS = ("anthropic", "openai", "fake")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
GROUPS = ("screening", "research", "kit", "resume", "audit", "outreach")
INT_KEYS = (
    "fit.passCutoff",
    "fit.reviewBandFloor",
    "resume.sendThreshold",
    "verdict.freshPostingHours",
    "obs.payloadRetentionDays",
    "obs.logRetentionDays",
    "obs.eventsRetentionDays",
    "obs.logMaxMb",
    "obs.maxDiskMb",
    "insights.minGroupSize",
)
BOOL_KEYS = ("twin.gitCommit", "ui.underTheHood", "dev.enabled")
# Scan settings (TP §3.6). Lists are stored as JSON text; `bridge.scanHistoryOffset` is the ingest cursor
# and is not editable.
SCAN_DEFAULTS: dict[str, str] = {
    "scan.times": "07:00,13:00",
    "scan.sinceDays": "3",
    "scan.verify": "true",
    "scan.titlesInclude": "[]",
    "scan.titlesExclude": '["Senior","Sr","Staff","Principal","Lead","Manager","Director"]',
    "scan.locations": '["United States","US remote"]',
    "scan.yearsOfExperience": "",
    "scan.aboveBand": "label",
    "scan.remoteRocketship": "true",  # also run the saved Remote Rocketship search (remote_rocketship.py)
    "bridge.scanHistoryOffset": "0",
}
SCAN_LIST_KEYS = ("scan.titlesInclude", "scan.titlesExclude", "scan.locations")
SCAN_KEYS = tuple(k for k in SCAN_DEFAULTS if k.startswith("scan."))
EDITABLE = (
    *INT_KEYS,
    *BOOL_KEYS,
    *SCAN_KEYS,
    "spend.monthlyCapUsd",
    "twin.root",
    *(f"{p}.{g}" for p in ("provider", "model", "effort") for g in GROUPS),
)
RANGES = {
    "obs.payloadRetentionDays": (1, 3650),
    "obs.logRetentionDays": (1, 3650),
    "obs.eventsRetentionDays": (1, 3650),
    "obs.logMaxMb": (1, 1000),
    "obs.maxDiskMb": (50, 100000),
    "insights.minGroupSize": (1, 1000),
}
MASTER_RESUME = "02_Resume_System/Master_Resume.md"


def provider_of(model: str) -> str:
    """Claude model IDs start with `claude-`; "fake" is the test provider; any other ID is OpenAI's."""
    if model == "fake":
        return "fake"
    return "anthropic" if model.startswith("claude-") else "openai"


def models_by_provider(priced: list[str], allow_fake: bool = False) -> dict[str, list[str]]:
    providers = PROVIDERS if allow_fake else tuple(p for p in PROVIDERS if p != "fake")
    return {p: sorted(m for m in priced if provider_of(m) == p) for p in providers}


def validate_settings(s: dict[str, str], priced: list[str], allow_fake: bool = False) -> list[str]:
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
    for k, (lo, hi) in RANGES.items():
        if not lo <= int(s[k]) <= hi:
            errors.append(f"{k} must be {lo}–{hi}.")
    for k in BOOL_KEYS:
        if s[k] not in ("true", "false"):
            errors.append(f"{k} must be true or false.")
    try:
        cap = float(s["spend.monthlyCapUsd"])
    except ValueError:
        errors.append("spend.monthlyCapUsd must be a number of dollars, such as 40.")
    else:
        if not math.isfinite(cap) or cap < 0:
            errors.append("spend.monthlyCapUsd must be 0 or more (0 pauses every new model call).")
    errors.extend(_validate_scan(s))
    root = s["twin.root"].strip()
    if root and not (Path(root).is_dir() and (Path(root) / MASTER_RESUME).is_file()):
        errors.append(
            "twin.root must be your Twin folder (it should contain 02_Resume_System/Master_Resume.md)."
        )
    for group in GROUPS:
        provider, model, effort = s[f"provider.{group}"], s[f"model.{group}"], s[f"effort.{group}"]
        if provider not in PROVIDERS or (provider == "fake" and not allow_fake):
            allowed = ", ".join(p for p in PROVIDERS if p != "fake" or allow_fake)
            errors.append(f"provider.{group} must be one of {allowed}.")
        elif provider_of(model) != provider:
            errors.append(f"model.{group} {model} is not a {provider} model; pick a model for that provider.")
        if model not in priced:
            errors.append(f"model.{group} {model} has no price in rules/pricing.json; add it first.")
        if effort not in EFFORTS:
            errors.append(f"effort.{group} must be one of {', '.join(EFFORTS)}.")
    return errors


def _validate_scan(s: dict[str, str]) -> list[str]:
    errors: list[str] = []
    v = {k: s.get(k, d) for k, d in SCAN_DEFAULTS.items()}
    times = [t.strip() for t in v["scan.times"].split(",") if t.strip()]
    if len(times) > 6 or not all(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t) for t in times):
        errors.append("scan.times must be up to 6 times as HH:MM, separated by commas.")
    try:
        if not 1 <= int(v["scan.sinceDays"]) <= 30:
            errors.append("scan.sinceDays must be 1–30.")
    except ValueError:
        errors.append("scan.sinceDays must be a whole number.")
    for k in ("scan.verify", "scan.remoteRocketship"):
        if v[k] not in ("true", "false"):
            errors.append(f"{k} must be true or false.")
    for k in SCAN_LIST_KEYS:
        try:
            data = json.loads(v[k])
        except ValueError:
            data = None
        if not (isinstance(data, list) and all(isinstance(x, str) for x in data)):
            errors.append(f"{k} must be a JSON list of text values.")
    years = v["scan.yearsOfExperience"].strip()
    if years:
        try:
            if not 0 <= int(years) <= 40:
                errors.append("scan.yearsOfExperience must be empty or 0–40.")
        except ValueError:
            errors.append("scan.yearsOfExperience must be empty or 0–40.")
    if v["scan.aboveBand"] not in ("label", "hide"):
        errors.append("scan.aboveBand must be label or hide.")
    return errors
