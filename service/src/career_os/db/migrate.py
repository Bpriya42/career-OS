import sqlite3
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path

from career_os.db.connection import connect, transaction

FK_OFF = "-- migrate: foreign_keys=off"
KEEP_BACKUPS = 10


def migrate(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    scripts = sorted(p for p in files("career_os.db.migrations").iterdir() if p.name.endswith(".sql"))
    with connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations"
            " (id INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
        )
        done = {r["name"] for r in conn.execute("SELECT name FROM schema_migrations")}
        pending = [s for s in scripts if s.name not in done]
        if pending and done:  # an existing database: back it up once before changing it
            _backup(conn, db_path, pending[0].name)
        for script in pending:
            sql = script.read_text(encoding="utf-8").replace(
                "CREATE TABLE schema_migrations", "CREATE TABLE IF NOT EXISTS schema_migrations"
            )
            fk_off = sql.lstrip().startswith(FK_OFF)
            if fk_off:
                conn.execute("PRAGMA foreign_keys = OFF")  # only effective outside a transaction
            try:
                with transaction(conn):
                    for stmt in filter(str.strip, sql.split(";")):
                        conn.execute(stmt)
                    if fk_off:
                        bad = conn.execute("PRAGMA foreign_key_check").fetchall()
                        if bad:
                            raise RuntimeError(f"{script.name}: foreign key check failed for {len(bad)} rows")
                    conn.execute(
                        "INSERT INTO schema_migrations (name, applied_at) VALUES (?, ?)",
                        (script.name, datetime.now(UTC).isoformat()),
                    )
            finally:
                if fk_off:
                    conn.execute("PRAGMA foreign_keys = ON")


def _backup(conn: sqlite3.Connection, db_path: Path, first_pending: str) -> None:
    folder = db_path.parent / "backups"
    folder.mkdir(exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    target = folder / f"{db_path.stem}-{stamp}-before-{first_pending.removesuffix('.sql')}.sqlite"
    dst = sqlite3.connect(target)
    try:
        conn.backup(dst)
    finally:
        dst.close()
    for old in sorted(folder.glob(f"{db_path.stem}-*.sqlite"))[:-KEEP_BACKUPS]:
        old.unlink()
