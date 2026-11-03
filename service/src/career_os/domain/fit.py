"""Fit score arithmetic (plan §7.5): the model picks buckets, code adds the points."""

from dataclasses import dataclass

from career_os.rules import FitRules


@dataclass(frozen=True)
class MustHaveCounts:
    direct: int
    transferable: int
    unknown: int
    missing: int


@dataclass(frozen=True)
class FitInputs:
    must_haves: MustHaveCounts  # counted AFTER quote verification (§10.6)
    responsibilities: str  # bucket keys from rules/scoring.json
    title_lane: str
    seniority_yoe: str
    location: str
    salary: str
    sponsorship: str
    ai_signal_count: int
    # keys: capability, responsibilities, titleLane, seniorityYoe, logistics, domainDepth
    justifications: dict[str, str]


@dataclass(frozen=True)
class Criterion:
    key: str
    label: str
    points: int
    max: int
    justification: str


@dataclass(frozen=True)
class FitBreakdown:
    total: int
    criteria: list[Criterion]


def compute_fit(r: FitRules, i: FitInputs) -> FitBreakdown:
    m = i.must_haves
    n = m.direct + m.transferable + m.unknown + m.missing
    cap_max = r.capability["max"]
    capability = 0 if n == 0 else round_half_up(cap_max * (m.direct + 0.5 * m.transferable) / n)
    if m.missing > 0:
        capability = min(capability, r.capability["missingCap"])

    lg = r.logistics
    logistics = min(
        int(lg["max"]),  # type: ignore[arg-type]
        lg["location"][i.location] + lg["salary"][i.salary] + lg["sponsorship"][i.sponsorship],  # type: ignore[index]
    )
    domain = next(pts for (minimum, pts) in r.domainDepth["bySignals"] if i.ai_signal_count >= minimum)  # type: ignore[union-attr]

    j = i.justifications
    rb, tl, sy = r.responsibilities, r.titleLane, r.seniorityYoe
    criteria = [
        Criterion("capability", "Mandatory capability match", capability, cap_max, j["capability"]),
        Criterion(
            "responsibilities",
            "Responsibilities / day-to-day",
            rb.buckets[i.responsibilities],
            rb.max,
            j["responsibilities"],
        ),
        Criterion("titleLane", "Role title / lane", tl.buckets[i.title_lane], tl.max, j["titleLane"]),
        Criterion(
            "seniorityYoe", "Seniority and YOE", sy.buckets[i.seniority_yoe], sy.max, j["seniorityYoe"]
        ),
        Criterion("logistics", "Logistics", logistics, int(lg["max"]), j["logistics"]),  # type: ignore[arg-type]
        Criterion(
            "domainDepth",
            "Domain and AI team depth",
            domain,
            int(r.domainDepth["max"]),  # type: ignore[arg-type]
            j["domainDepth"],
        ),
    ]
    return FitBreakdown(sum(c.points for c in criteria), criteria)


def round_half_up(x: float) -> int:
    """The archetype says 'round to the nearest point'. Python's round() is banker's rounding; use half-up."""
    return int(x + 0.5)
