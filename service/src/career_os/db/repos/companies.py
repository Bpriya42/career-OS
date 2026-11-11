"""companies and company_suggestions (TP §3, §4.6; WP B5)."""

import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

from career_os.db.repos.base import AreaRepo
from career_os.domain.contracts.companies import CompanyRow, SuggestionRow
from career_os.domain.dedupe import company_key

OPEN_ROLE_DAYS = 30
CLOSED_COLUMNS = ("rejected", "removed")


class DuplicateCompany(Exception):
    pass


def _now() -> str:
    return datetime.now(UTC).isoformat()


class CompaniesRepo(AreaRepo):
    # ---- counts ----

    def _counts(self, conn) -> tuple[Counter, Counter]:
        """(open roles by company id, people by company key). Jobs without company_id match by name."""
        by_id = {r["id"]: r["name_norm"] for r in conn.execute("SELECT id, name_norm FROM companies")}
        id_of = {v: k for k, v in by_id.items()}
        roles: Counter = Counter()
        since = (datetime.now(UTC) - timedelta(days=OPEN_ROLE_DAYS)).isoformat()
        for r in conn.execute(
            "SELECT company_id, COUNT(*) n FROM scan_results"
            " WHERE company_id IS NOT NULL AND dismissed_at IS NULL AND created_at >= ? GROUP BY company_id",
            (since,),
        ):
            roles[r["company_id"]] += r["n"]
        marks = ",".join("?" * len(CLOSED_COLUMNS))
        for r in conn.execute(
            f"SELECT company_id, company FROM jobs WHERE column_key NOT IN ({marks})", CLOSED_COLUMNS
        ):
            cid = r["company_id"] or id_of.get(company_key(r["company"]))
            if cid is not None:
                roles[cid] += 1
        people: Counter = Counter()
        for r in conn.execute("SELECT company FROM contacts WHERE company <> ''"):
            people[company_key(r["company"])] += 1
        return roles, people

    def _row(self, r, roles: Counter, people: Counter) -> CompanyRow:
        return CompanyRow(
            id=r["id"],
            name=r["name"],
            tier=r["tier"],
            careersUrl=r["careers_url"],
            apiUrl=r["api_url"],
            provider=r["provider"],
            enabled=bool(r["enabled"]),
            health=r["health"],
            healthReason=r["health_reason"],
            failingSince=r["failing_since"],
            openRoles=roles[r["id"]],
            peopleCount=people[r["name_norm"]],
            source=r["source"],
        )

    # ---- companies ----

    def list_rows(self) -> list[CompanyRow]:
        with self.ro() as conn:
            roles, people = self._counts(conn)
            rows = conn.execute("SELECT * FROM companies ORDER BY tier, name_norm").fetchall()
            return [self._row(r, roles, people) for r in rows]

    def get_row(self, company_id: int) -> CompanyRow | None:
        with self.ro() as conn:
            r = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
            if r is None:
                return None
            roles, people = self._counts(conn)
            return self._row(r, roles, people)

    def list_enabled_raw(self) -> list:
        with self.ro() as conn:
            return conn.execute("SELECT * FROM companies WHERE enabled = 1 ORDER BY name_norm").fetchall()

    def get_raw(self, company_id: int):
        with self.ro() as conn:
            return conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()

    def find_by_name(self, name: str):
        with self.ro() as conn:
            return conn.execute(
                "SELECT * FROM companies WHERE name_norm = ?", (company_key(name),)
            ).fetchone()

    def tracked_keys(self) -> set[str]:
        with self.ro() as conn:
            return {r["name_norm"] for r in conn.execute("SELECT name_norm FROM companies")}

    def insert(
        self,
        name: str,
        *,
        careers_url: str = "",
        api_url: str | None = None,
        provider: str | None = None,
        tier: str = "B",
        source: str = "manual",
    ) -> int:
        """Raises DuplicateCompany when the normalised name is already tracked."""
        now = _now()
        with self.tx() as conn:
            if conn.execute("SELECT 1 FROM companies WHERE name_norm = ?", (company_key(name),)).fetchone():
                raise DuplicateCompany(name)
            return conn.execute(
                "INSERT INTO companies (name, name_norm, tier, careers_url, api_url, provider, source,"
                " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    name.strip(),
                    company_key(name),
                    tier,
                    (careers_url or "").strip(),
                    api_url or None,
                    provider or None,
                    source,
                    now,
                    now,
                ),
            ).lastrowid

    def update(self, company_id: int, fields: dict[str, Any]) -> None:
        """`fields` keys are column names; a `name` also refreshes `name_norm`. Raises DuplicateCompany."""
        if not fields:
            return
        cols = dict(fields)
        if "name" in cols:
            cols["name_norm"] = company_key(cols["name"])
        cols["updated_at"] = _now()
        sets = ", ".join(f"{k} = ?" for k in cols)
        with self.tx() as conn:
            if (
                "name_norm" in cols
                and conn.execute(
                    "SELECT 1 FROM companies WHERE name_norm = ? AND id <> ?", (cols["name_norm"], company_id)
                ).fetchone()
            ):
                raise DuplicateCompany(cols["name"])
            conn.execute(f"UPDATE companies SET {sets} WHERE id = ?", (*cols.values(), company_id))

    def delete(self, company_id: int) -> bool:
        with self.tx() as conn:
            return conn.execute("DELETE FROM companies WHERE id = ?", (company_id,)).rowcount > 0

    # ---- suggestions ----

    def upsert_suggestion(self, name: str, kind: str, detail: dict[str, Any]) -> bool:
        """Insert or refresh a suggestion; a dismissed or added one keeps its status. False if tracked."""
        key = company_key(name)
        now = _now()
        with self.tx() as conn:
            if conn.execute("SELECT 1 FROM companies WHERE name_norm = ?", (key,)).fetchone():
                return False
            conn.execute(
                "INSERT INTO company_suggestions (name, name_norm, kind, detail, first_seen_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?)"
                " ON CONFLICT (kind, name_norm) DO UPDATE SET detail = excluded.detail,"
                " updated_at = excluded.updated_at",
                (name.strip(), key, kind, json.dumps(detail), now, now),
            )
            return True

    def list_suggestions(self) -> list[SuggestionRow]:
        with self.ro() as conn:
            tracked = {r["name_norm"] for r in conn.execute("SELECT name_norm FROM companies")}
            rows = conn.execute(
                "SELECT * FROM company_suggestions WHERE status = 'new' ORDER BY first_seen_at DESC, id DESC"
            ).fetchall()
        return [
            SuggestionRow(
                id=r["id"],
                name=r["name"],
                kind=r["kind"],
                detail=json.loads(r["detail"] or "{}"),
                firstSeenAt=r["first_seen_at"],
            )
            for r in rows
            if r["name_norm"] not in tracked
        ]

    def get_suggestion(self, suggestion_id: int):
        with self.ro() as conn:
            return conn.execute("SELECT * FROM company_suggestions WHERE id = ?", (suggestion_id,)).fetchone()

    def set_suggestion_status(self, suggestion_id: int, status: str) -> None:
        with self.tx() as conn:
            conn.execute(
                "UPDATE company_suggestions SET status = ?, updated_at = ? WHERE id = ?",
                (status, _now(), suggestion_id),
            )
