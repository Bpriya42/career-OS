"""Keyword coverage (plan §7.9): OR-groups count as one must-have unit."""

from dataclasses import dataclass


@dataclass(frozen=True)
class KeywordItem:
    keyword: str  # JD wording, verbatim
    group: str | None  # OR-group id; members share it
    tier: str  # "must" | "bonus"
    covered: bool
    proving_quote: str | None


def must_have_coverage_pct(items: list[KeywordItem]) -> int:
    units: dict[str, bool] = {}
    for k in items:
        if k.tier != "must":
            continue
        uid = k.group or f"solo:{k.keyword}"
        units[uid] = units.get(uid, False) or k.covered
    if not units:
        return 0
    return int(100 * sum(units.values()) / len(units) + 0.5)
