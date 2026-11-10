import re

from career_os.rules import rule_ref


def test_file_versions(rules):
    assert rules.fileVersions
    assert all(re.fullmatch(r"[0-9a-f]{12}", v) for v in rules.fileVersions.values())
    assert "gates.json" in rules.fileVersions
    assert re.fullmatch(r"gates\.json@[0-9a-f]{12}", rule_ref(rules, "gates.json"))
