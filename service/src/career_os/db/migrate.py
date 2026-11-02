from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path

from career_os.db.connection import connect, transaction


def migrate(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    scripts = sorted(p for p in files("career_os.db.migrations").iterdir() if p.name.endswith(".sql"))
    with connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations"
            " (id INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
        )
        done = {r["name"] for r in conn.execute("SELECT name FROM schema_migrations")}
        for script in scripts:
            if script.name in done:
                continue
            sql = script.read_text(encoding="utf-8").replace(
                "CREATE TABLE schema_migrations", "CREATE TABLE IF NOT EXISTS schema_migrations"
            )
            with transaction(conn):
                for stmt in filter(str.strip, sql.split(";")):
                    conn.execute(stmt)
                conn.execute(
                    "INSERT INTO schema_migrations (name, applied_at) VALUES (?, ?)",
                    (script.name, datetime.now(UTC).isoformat()),
                )
