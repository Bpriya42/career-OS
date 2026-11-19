import pytest

from career_os.domain.settings import EDITABLE, SCAN_DEFAULTS, _validate_scan


def test_defaults_are_valid_and_the_cursor_is_not_editable() -> None:
    assert _validate_scan(SCAN_DEFAULTS) == []
    assert "scan.times" in EDITABLE and "bridge.scanHistoryOffset" not in EDITABLE
    assert SCAN_DEFAULTS["scan.times"] == "07:00,13:00" and SCAN_DEFAULTS["scan.aboveBand"] == "label"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("scan.times", "7am"),
        ("scan.times", "07:00,08:00,09:00,10:00,11:00,12:00,13:00"),
        ("scan.sinceDays", "0"),
        ("scan.sinceDays", "31"),
        ("scan.verify", "yes"),
        ("scan.remoteRocketship", "yes"),
        ("scan.titlesExclude", "Senior"),
        ("scan.locations", "[1, 2]"),
        ("scan.yearsOfExperience", "41"),
        ("scan.yearsOfExperience", "many"),
        ("scan.aboveBand", "drop"),
    ],
)
def test_bad_values_are_rejected(key, value) -> None:
    assert _validate_scan(SCAN_DEFAULTS | {key: value})


def test_empty_times_and_years_are_allowed() -> None:
    assert _validate_scan(SCAN_DEFAULTS | {"scan.times": "", "scan.yearsOfExperience": "0"}) == []
