from pathlib import Path

import pytest

from career_os.db.migrate import migrate
from career_os.db.repos.obs import ObsRepo


@pytest.fixture
def dbp(tmp_path: Path) -> Path:
    p = tmp_path / "t.sqlite"
    migrate(p)
    return p


@pytest.fixture
def repo(dbp: Path) -> ObsRepo:
    return ObsRepo(dbp)
