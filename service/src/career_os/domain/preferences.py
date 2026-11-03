"""Preferences (scoring v2): how much the candidate wants the job. Shown and used for ordering only;
never part of capability or routing (the salary hold flag is a gate-side rule, not this)."""

from dataclasses import dataclass

from career_os.rules import PreferenceRules


@dataclass(frozen=True)
class PreferenceInputs:
    work_lane: str  # bucket keys from rules/scoring.json "preference"
    title_lane: str
    location: str
    salary: str
    sponsorship: str
    ai_signal_count: int
    # keys: workLane, titleLane, logistics, domainDepth (logistics covers location, salary, sponsorship)
    justifications: dict[str, str]


@dataclass(frozen=True)
class PreferenceItem:
    key: str
    label: str
    bucket: str
    rating: str  # Preferred | Acceptable | Unknown | Outside preference
    points: int
    max: int
    justification: str


@dataclass(frozen=True)
class PreferenceSummary:
    items: list[PreferenceItem]
    score: int  # for ordering cards only
    max: int

    @property
    def outside(self) -> list[str]:
        return [i.key for i in self.items if i.rating == "Outside preference"]


def compute_preferences(r: PreferenceRules, i: PreferenceInputs) -> PreferenceSummary:
    j = i.justifications
    items = []
    for key, label, bucket, why in (
        ("workLane", "Work lane", i.work_lane, j["workLane"]),
        ("titleLane", "Title", i.title_lane, j["titleLane"]),
        ("location", "Location", i.location, j["logistics"]),
        ("salary", "Salary", i.salary, j["logistics"]),
        ("sponsorship", "Sponsorship", i.sponsorship, j["logistics"]),
    ):
        table = getattr(r, key)
        items.append(
            PreferenceItem(key, label, bucket, table.labels[bucket], table.buckets[bucket], table.max, why)
        )
    minimum, pts, rating = next(row for row in r.domainDepth.bySignals if i.ai_signal_count >= row[0])
    items.append(
        PreferenceItem(
            "domainDepth",
            "AI depth",
            f"signals_{minimum}_plus",
            rating,
            pts,
            r.domainDepth.max,
            j["domainDepth"],
        )
    )
    return PreferenceSummary(items, sum(x.points for x in items), sum(x.max for x in items))


def salary_bucket(
    model_bucket: str, top: int | None, currency: str | None, floor_usd: int, target_usd: int
) -> str:
    """A structured USD salary overrides the model's reading; compare the top of the range."""
    if top is None or (currency or "USD") != "USD":
        return model_bucket
    if top >= target_usd:
        return "at_or_above_target"
    if top >= floor_usd:
        return "between_floor_and_target"
    return "below_floor"
