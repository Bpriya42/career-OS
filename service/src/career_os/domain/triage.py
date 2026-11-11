"""Discover triage (TP §4.5): which group a scanned posting belongs in. Pure."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

from career_os.domain.decision import Decision
from career_os.domain.lanes import lane_points
from career_os.domain.types import TriageGroup
from career_os.rules import GatesRules, LanesRules

WORTH_POINTS = 3
SENIOR_REASON = "Senior / Staff title"
_US = re.compile(r"\b(us|usa|united states)\b", re.IGNORECASE)
_REMOTE = re.compile(r"\bremote\b", re.IGNORECASE)
_US_ALIASES = ("us", "usa", "united states")
_SPLIT = re.compile(r"\s*(?:\||;|\s/\s)\s*")
_US_STATE_CODES = frozenset(
    ("AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY")
    + ("LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND")
    + ("OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC")
)
_US_STATE_NAMES = (
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware",
    "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky",
    "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi", "Missouri",
    "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico", "New York",
    "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island",
    "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
    "West Virginia", "Wisconsin", "Wyoming", "District of Columbia",
)  # fmt: skip
_US_STATE_NAME = re.compile(r"\b(?:" + "|".join(_US_STATE_NAMES) + r")\b", re.IGNORECASE)
_US_WORD = re.compile(r"\b(?:us|usa|u\.s\.(?:a\.)?|united states)(?!\w)", re.IGNORECASE)
_FOREIGN_CITIES = (  # cities whose country code is also a US state code (DE, IL, IN, CA)
    ("berlin", "munich", "hamburg", "frankfurt", "tel aviv", "haifa", "jerusalem")
    + ("bengaluru", "bangalore", "hyderabad", "pune", "chennai", "mumbai", "toronto", "vancouver", "montreal")
)
_NON_US_WORD = re.compile(
    r"\b(?:canada|india|israel|germany|tbilisi|uk|united kingdom|(?<!new )mexico|brazil|colombia|argentina"
    r"|indonesia|" + "|".join(_FOREIGN_CITIES) + r")\b",
    re.IGNORECASE,
)
_CITY_STATE = re.compile(r",\s*([A-Z]{2})(?:\s+\d{5}(?:-\d{4})?)?$")


@dataclass(frozen=True)
class TriageSettings:
    titles_exclude: tuple[str, ...] = ()
    locations: tuple[str, ...] = ()
    above_band: str = "label"  # label | hide


def title_excluded(title: str, exclude: tuple[str, ...]) -> bool:
    """Whole-word, case-insensitive match of any exclusion term."""
    return any(
        t.strip() and re.search(rf"(?<![\w]){re.escape(t.strip())}(?![\w])", title, re.IGNORECASE)
        for t in exclude
    )


def _us_segment(seg: str) -> bool:
    """A US place: "<City>, <STATE>" (upper-case code; "ON" is not a state), a state name, or a US word."""
    if _NON_US_WORD.search(seg):
        return False
    m = _CITY_STATE.search(seg) if seg.count(",") == 1 else None
    return bool((m and m.group(1) in _US_STATE_CODES) or _US_STATE_NAME.search(seg) or _US_WORD.search(seg))


def location_ok(location: str, locations: tuple[str, ...]) -> bool | None:
    """True: a configured location appears, "remote" with a US marker, or (when "United States"/"US"/"USA" is
    configured) any "|" ";" " / " segment is a US city/state. None: empty, or bare "Remote". False: else."""
    text = (location or "").strip()
    if not text:
        return None
    low = text.lower()
    if any(loc.strip() and loc.strip().lower() in low for loc in locations):
        return True
    if _REMOTE.search(text) and _US.search(text):
        return True
    if any(loc.strip().lower() in _US_ALIASES for loc in locations) and any(
        _us_segment(seg) for seg in _SPLIT.split(text)
    ):
        return True
    if re.sub(r"[^a-z]+", " ", low).strip() in ("remote", "remote anywhere", "anywhere"):
        return None
    return False


def triage(
    title: str,
    location: str,
    posted_at: datetime | None,
    now: datetime,
    s: TriageSettings,
    lanes: LanesRules,
    gates: GatesRules | None,
    rule_ref: str,
    *,
    above_band: bool = False,
) -> tuple[TriageGroup, str, Decision]:
    """worth: a lane title rule scores ≥ 3 points, the location passes, and not (above band and hide).
    maybe: 1–2 lane points, or the location is unclear, or above band with scan.aboveBand = label.
    skip: no lane points, a Senior/Staff-type title, or everything else.
    `gates` and `now` are part of the contract; the exclusion list comes from scan.titlesExclude."""
    points = lane_points(lanes, title)
    best = max(lanes.order, key=lambda k: (points[k], -lanes.order.index(k)))
    top = points[best]
    loc = location_ok(location, s.locations)
    verdict = {True: "location matches", None: "location unclear", False: "outside your locations"}[loc]
    reason = f"{lanes.lanes[best].label} title · {verdict}"
    if above_band:
        reason += " · asks more years than your band"
    if title_excluded(title, s.titles_exclude):
        group: TriageGroup = "skip"
        reason = SENIOR_REASON
    elif top == 0:
        group, reason = "skip", "No role lane matches the title"
    elif top >= WORTH_POINTS and loc is True and not above_band:
        group = "worth"
    elif above_band and s.above_band == "hide" and top >= WORTH_POINTS and loc is True:
        group = "skip"
    elif top < WORTH_POINTS or loc is None or (above_band and s.above_band == "label"):
        group = "maybe"
    else:
        group = "skip"
    decision = Decision(
        kind="triage",
        subject_type="scan_result",
        subject_id=None,
        inputs={
            "title": title,
            "location": location,
            "postedAt": posted_at.isoformat() if posted_at else None,
            "aboveBand": above_band,
            "settings": {
                "titlesExclude": list(s.titles_exclude),
                "locations": list(s.locations),
                "aboveBand": s.above_band,
            },
        },
        rule_ref=rule_ref,
        result={"group": group, "reason": reason, "lane": best, "points": top},
        result_key=group,
    )
    return group, reason, decision
