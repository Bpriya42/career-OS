# service/src/career_os/db/repos/base.py   (created by WP A1)
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol

from career_os.db.connection import connect, transaction


class HasDbPath(Protocol):
    db_path: Path


class AreaRepo:
    """Base for area repos. Construct with a path or anything that has `.db_path` (Repo, Config)."""

    def __init__(self, src: Path | HasDbPath):
        self.db_path = src if isinstance(src, Path) else src.db_path

    @contextmanager
    def tx(self) -> Iterator:
        with connect(self.db_path) as conn, transaction(conn):
            yield conn

    @contextmanager
    def ro(self) -> Iterator:
        with connect(self.db_path) as conn:
            yield conn
