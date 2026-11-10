"""Seed the companies table from a CSV (PB-D25, PL-D17).

Usage (from the repo root):
    uv run --project service python scripts/seed_companies.py --csv companies.csv [--tier B] [--resolve] [--apply]

CSV columns: `name[,careers_url[,tier]]` (header row optional). Without a careers URL and with `--resolve`,
the board is looked up with discover-ats in batches of 25 (preview only; discover-ats is never run with
--write). Prints one line per row. Dry run by default; `--apply` inserts the rows. Re-running skips companies
already tracked. The script reads only the CSV; it never reads JobRadar's database.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "service" / "src"))

from career_os.config import Config  # noqa: E402
from career_os.db.migrate import migrate  # noqa: E402
from career_os.db.repos.companies import CompaniesRepo, DuplicateCompany  # noqa: E402
from career_os.domain.dedupe import company_key  # noqa: E402

BATCH = 25
TIERS = ("A", "B", "C")


@dataclass
class Row:
    name: str
    careers_url: str = ""
    api_url: str | None = None
    provider: str | None = None
    tier: str = "B"
    openRoles: int | None = None
    note: str = ""  # what will happen / happened


def read_csv(path: Path, default_tier: str) -> list[Row]:
    rows: list[Row] = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        for i, cells in enumerate(csv.reader(f)):
            cells = [c.strip() for c in cells] + ["", "", ""]
            name, url, tier = cells[0], cells[1], cells[2].upper()
            if not name or (i == 0 and name.lower() == "name"):
                continue
            rows.append(Row(name=name, careers_url=url, tier=tier if tier in TIERS else default_tier))
    return rows


def resolve(rows: list[Row], cfg: Config, src) -> None:
    from career_os.worker.task_handlers.companies import resolve_names

    todo = [r for r in rows if not r.careers_url]
    for i in range(0, len(todo), BATCH):
        batch = todo[i : i + BATCH]
        res = resolve_names(cfg, src, [r.name for r in batch])
        found = {company_key(b.name): b for b in res.resolved}
        why = {company_key(u.name): u.reason for u in res.unresolved}
        for r in batch:
            b = found.get(company_key(r.name))
            if b:
                r.careers_url, r.api_url, r.provider, r.openRoles = b.careersUrl, b.apiUrl, b.provider, b.openRoles
                r.note = f"board found ({b.provider})"
            else:
                r.note = "no board found: " + why.get(company_key(r.name), "not resolved").split(".")[0][:80]


def run(csv_path: Path, db: Path, cfg: Config, tier: str, do_resolve: bool, apply: bool) -> list[Row]:
    rows = read_csv(csv_path, tier)
    migrate(db)
    repo = CompaniesRepo(db)
    tracked = repo.tracked_keys()
    seen: set[str] = set()
    fresh = []
    for r in rows:
        key = company_key(r.name)
        if key in tracked or key in seen:
            r.note = "already tracked, skipped"
        else:
            seen.add(key)
            fresh.append(r)
    if do_resolve:
        resolve(fresh, cfg, db_src(db))
    for r in fresh:
        if apply:
            try:
                repo.insert(
                    r.name,
                    careers_url=r.careers_url,
                    api_url=r.api_url,
                    provider=r.provider,
                    tier=r.tier,
                    source="seed",
                )
                r.note = ("added; " + r.note).rstrip("; ")
            except DuplicateCompany:
                r.note = "already tracked, skipped"
        elif not r.note:
            r.note = "would add" + ("" if r.careers_url else " (no board link yet; use --resolve)")
        else:
            r.note = "would add; " + r.note
    return rows


class db_src:  # noqa: N801 - minimal event sink: anything with `.db_path`
    def __init__(self, db: Path):
        self.db_path = db


def print_table(rows: list[Row], apply: bool) -> None:
    print(f"{'Company':32} {'Tier':4} {'Provider':16} {'Roles':>5}  Result")
    for r in rows:
        roles = "" if r.openRoles is None else str(r.openRoles)
        print(f"{r.name[:32]:32} {r.tier:4} {(r.provider or '-')[:16]:16} {roles:>5}  {r.note}")
    if not apply:
        print("\nDry run: nothing was written. Re-run with --apply to add these companies.")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--csv", type=Path, required=True, help="name[,careers_url[,tier]] per line")
    ap.add_argument("--tier", choices=TIERS, default="B", help="tier for rows without one (default B)")
    ap.add_argument("--resolve", action="store_true", help="look up boards for rows without a careers URL")
    ap.add_argument("--apply", action="store_true", help="insert the rows (default is a dry run)")
    ap.add_argument("--db", type=Path, default=None, help="database file (default: the service database)")
    a = ap.parse_args(argv)
    if not a.csv.is_file():
        print(f"Cannot find {a.csv}.", file=sys.stderr)
        return 2
    data = Path(os.environ["CAREER_OS_DATA_DIR"]) if os.environ.get("CAREER_OS_DATA_DIR") else REPO / "data"
    data.mkdir(parents=True, exist_ok=True)
    db = a.db or data / "career-os.sqlite"
    cfg = Config(
        repo=REPO,
        data_dir=data,
        db_path=db,
        apps_dir=data / "applications",
        profile_dir=REPO / "profile",
        rules_dir=REPO / "rules",
        port=0,
        token="",
        latex_bin=None,
        api_key_set=False,
    )
    try:
        rows = run(a.csv, db, cfg, a.tier, a.resolve, a.apply)
    except Exception as e:  # BridgeUnavailable, RuntimeError from the bridge: plain sentence
        print(f"Could not resolve boards: {e}", file=sys.stderr)
        return 1
    print_table(rows, a.apply)
    return 0


if __name__ == "__main__":
    sys.exit(main())
