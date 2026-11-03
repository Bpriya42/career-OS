"""Every committed rules/*.json file validates against career_os.rules (plan §6)."""

import json
from pathlib import Path

import pytest

from career_os.rules import (
    GatesRules,
    LanesRules,
    NetworkingRules,
    Pricing,
    Rules,
    ScoringRules,
    load_rules,
)

RULES_DIR = Path(__file__).resolve().parents[2] / "rules"


@pytest.mark.parametrize(
    ("name", "model"),
    [
        ("lanes.json", LanesRules),
        ("gates.json", GatesRules),
        ("scoring.json", ScoringRules),
        ("pricing.json", Pricing),
        ("networking.json", NetworkingRules),
    ],
)
def test_each_file_validates(name: str, model: type) -> None:
    model.model_validate_json((RULES_DIR / name).read_text(encoding="utf-8"))


def test_load_rules() -> None:
    rules = load_rules(RULES_DIR)
    assert isinstance(rules, Rules)
    assert rules.scoring.fit.maxima() == {
        "capability": 30,
        "responsibilities": 15,
        "titleLane": 15,
        "seniorityYoe": 15,
        "logistics": 15,
        "domainDepth": 10,
    }
    assert sum(rules.scoring.fit.maxima().values()) == 100
    assert sum(c.max for c in rules.scoring.resume.criteria) == 100
    cap = rules.scoring.capability
    assert cap.requirements.max + cap.centralWork.max + cap.scope.max == 100
    assert len(rules.rulesVersion) == 12


def test_every_bucket_has_a_description_and_a_rating() -> None:
    s = load_rules(RULES_DIR).scoring
    for table in (s.capability.centralWork, s.capability.scope):
        assert set(table.descriptions) == set(table.buckets)
        assert table.max == max(table.buckets.values())
    for key in ("workLane", "titleLane", "location", "salary", "sponsorship"):
        table = getattr(s.preference, key)
        assert set(table.descriptions) == set(table.buckets) == set(table.labels), key
        assert table.max == max(table.buckets.values()), key


def test_lane_tables_are_consistent() -> None:
    lanes = load_rules(RULES_DIR).lanes
    assert set(lanes.order) == set(lanes.lanes)
    assert lanes.default in lanes.lanes
    assert sorted(d.block for d in lanes.lanes.values()) == list(range(1, 8))


def test_gate_outcomes_are_three_valued() -> None:
    gates = load_rules(RULES_DIR).gates
    for table in (gates.location, gates.workAuthorization):
        assert set(table.values()) <= {"pass", "fail", "unclear"}
        assert table["silent"] == "pass"
    assert gates.softFlags.holdForReview == ["salary_below_floor"]


def test_every_company_type_has_a_first_move() -> None:
    net = load_rules(RULES_DIR).networking
    assert {m.companyType for m in net.firstMoves} == set(net.companyTypes)


def test_web_search_price_per_provider() -> None:
    assert set(load_rules(RULES_DIR).pricing.webSearchPer1000) == {"anthropic", "openai"}


def test_invalid_file_names_the_path(tmp_path: Path) -> None:
    for f in RULES_DIR.glob("*.json"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    bad = json.loads((tmp_path / "scoring.json").read_text(encoding="utf-8"))
    bad["routing"]["passCutoff"] = 101
    (tmp_path / "scoring.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError, match="routing.passCutoff"):
        load_rules(tmp_path)
