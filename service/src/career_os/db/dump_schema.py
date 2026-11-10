"""Print the schema of a freshly migrated database (for tests/db/schema.snapshot.sql)."""

import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from career_os.db.migrate import migrate


def dump(db: Path) -> str:
    with closing(sqlite3.connect(db)) as c:
        rows = c.execute(
            "SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL"
            " AND name NOT LIKE 'sqlite_%' ORDER BY type, name"
        ).fetchall()
    return "".join(f"-- {t} {n}\n{s.strip()};\n\n" for t, n, s in rows)


def main() -> None:
    with tempfile.TemporaryDirectory() as d:
        db = Path(d) / "s.sqlite"
        migrate(db)
        sys.stdout.write(dump(db))


if __name__ == "__main__":
    main()
