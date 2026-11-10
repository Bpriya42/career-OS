"""vendor/career-ops/ matches VENDOR.json byte for byte (TP ADR-0024)."""

import hashlib
import json
from pathlib import Path

VENDOR = Path(__file__).resolve().parents[3] / "vendor" / "career-ops"


def _actual() -> dict[str, str]:
    out: dict[str, str] = {}
    for p in VENDOR.rglob("*"):
        rel = p.relative_to(VENDOR)
        if "node_modules" in rel.parts or not p.is_file() or rel.as_posix() == "VENDOR.json":
            continue
        out[rel.as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def test_vendor_manifest_matches_files():
    manifest = json.loads((VENDOR / "VENDOR.json").read_text(encoding="utf-8"))
    assert manifest["repo"] == "career-ops-hq/career-ops"
    assert manifest["commit"].startswith("35b7c53")
    expected, actual = manifest["files"], _actual()
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    changed = sorted(k for k in expected.keys() & actual.keys() if expected[k] != actual[k])
    assert (missing, extra, changed) == ([], [], []), f"missing={missing} extra={extra} changed={changed}"


def test_vendor_has_entry_points():
    assert (VENDOR / "scan.mjs").is_file()
    assert (VENDOR / "LICENSE").is_file()
