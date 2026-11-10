from pathlib import Path
from types import SimpleNamespace

import pytest

from career_os.twin_paths import TWIN_FILES, effective_twin_root, lane_path, resolve


def test_resolve_refuses_parent_traversal(tmp_path: Path) -> None:
    root = tmp_path / "twin"
    root.mkdir()
    with pytest.raises(ValueError, match="outside the Twin folder"):
        resolve(root, "../secret.md")
    with pytest.raises(ValueError):
        resolve(root, "02_Resume_System/../../x.md")
    assert (
        resolve(root, "02_Resume_System/Master_Resume.md")
        == root.resolve() / "02_Resume_System/Master_Resume.md"
    )


def test_lane_path() -> None:
    assert lane_path("Role_2_AIML_Engineer.md") == TWIN_FILES["lane:aiml"]


def test_effective_twin_root_prefers_setting(tmp_path: Path) -> None:
    cfg = SimpleNamespace(twin_root=tmp_path / "env")
    assert effective_twin_root(cfg, {"twin.root": str(tmp_path / "db")}) == tmp_path / "db"
    assert effective_twin_root(cfg, {"twin.root": "  "}) == tmp_path / "env"
    assert effective_twin_root(cfg, {}) == tmp_path / "env"
    assert effective_twin_root(SimpleNamespace(twin_root=None), {}) is None
