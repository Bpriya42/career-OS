from dataclasses import dataclass

from career_os.rules import LaneKey, LanesRules


@dataclass(frozen=True)
class LaneResult:
    primary: LaneKey
    secondary: LaneKey | None
    scores: dict[LaneKey, int]
    defaulted: bool


def lane_points(rules: LanesRules, title: str, signals: str = "") -> dict[LaneKey, int]:
    """Points per lane for a title (plus optional signal text), in rules.order."""
    text = f"{title} {signals}".lower()

    def has(term: str) -> bool:
        return term in text

    scores: dict[LaneKey, int] = {k: 0 for k in rules.order}
    for r in rules.rules:
        any_ok = any(has(t) for t in r.any) if r.any else True
        all_ok = all(has(t) for t in r.all) if r.all else True
        any2_ok = any(has(t) for t in r.anyOf2) if r.anyOf2 else True
        if any_ok and all_ok and any2_ok:
            scores[r.lane] += r.points
    return scores


def classify_lane(rules: LanesRules, title: str, signals: str) -> LaneResult:
    scores = lane_points(rules, title, signals)
    ranked = sorted(rules.order, key=lambda k: -scores[k])  # stable: ties keep declared order
    top = ranked[0]
    defaulted = scores[top] == 0
    primary = rules.default if defaulted else top
    secondary = next((k for k in ranked if k != primary and scores[k] > 0), None)
    return LaneResult(primary, secondary, scores, defaulted)
