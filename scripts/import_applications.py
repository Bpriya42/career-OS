"""Import past applications from the Twin tracker (PL-D7, TP 3.4 migration 007, TP 4.3).

Usage (from the repo root):
    uv run --project service python scripts/import_applications.py [--twin <path>] [--apply]

Reads `<twin>/03_Applications/TRACKER.md` (twin from --twin, else TWIN_ROOT). Prints one line per row with the
company/title guess and what would happen. Dry run by default; `--apply` inserts the rows. Re-running skips
rows whose `import_key` (the folder name) already exists. The Twin is only read.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "service" / "src"))

from career_os.db.migrate import migrate  # noqa: E402
from career_os.db.repo import Repo  # noqa: E402
from career_os.domain.contracts.jobs import ImportedStatus  # noqa: E402
from career_os.domain.models import JobDraft  # noqa: E402

ROLE_WORDS = {
    "Engineer", "Engineering", "Developer", "Scientist", "Intern", "Analyst", "Fellowship", "Staff",
    "Member", "Software", "Machine", "AI", "ML", "Data", "Research", "Applied", "Forward", "Junior",
    "Senior", "Associate", "Quantitative", "Support", "Full", "Python", "Product", "Founding", "Backend",
    "Frontend", "Platform", "Solutions", "Technical", "Rotational", "AIML", "GenAI", "Agentic", "FDE",
}  # fmt: skip
KIT_PREFIX = re.compile(r"^#\s*(?:application kit\b\s*[:—–-]?\s*)?", re.IGNORECASE)
KIT_SUFFIX = re.compile(r"\s*[—–-]?\s*application kit$", re.IGNORECASE)
HEADING_SEPS = (" — ", " – ", " | ", " / ", " - ", ": ", ", ")
LINK = re.compile(r"\[(?P<text>[^\]]+)\]\((?P<target>[^)]*)\)")
FOLDER_DATE = re.compile(r"^(\d{4})-?(\d{2})-?(\d{2})")
STATUS_BY_KEY: dict[str, ImportedStatus] = {
    s.casefold(): s
    for s in (
        "Not applied", "Applied", "Screen", "Interview", "Offer", "Accepted", "Rejected - no response",
        "Rejected after screen", "Rejected after interview", "Closed - business needs", "Withdrew", "Skipped",
    )
}  # fmt: skip


@dataclass
class Row:
    folder: str
    date: str
    company: str
    title: str
    split: str  # "kit" | "heuristic" | "fallback"
    status: ImportedStatus | None  # None = Unknown
    score: int | None


def split_by_role_words(text: str) -> tuple[str, str, str]:
    words = text.split()
    for i, w in enumerate(words):
        if i > 0 and w.strip(",:;()") in ROLE_WORDS:
            return " ".join(words[:i]), " ".join(words[i:]), "heuristic"
    if len(words) > 1:
        return words[0], " ".join(words[1:]), "fallback"
    return text, text, "fallback"


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def heading_split(heading: str, link_text: str) -> tuple[str, str] | None:
    """(company, title) from a kit's first heading, in any of the shapes the kits use ("Application kit:
    Company — Title", "Application Kit — Company / Title", "Title @ Company", "Company | Title",
    "Title, Company"). A split counts only when its company matches the start of the tracker's link text
    (folders are named Company_Title), so "Application Kit" or a job title is never taken as the company."""
    text = KIT_PREFIX.sub("", heading.strip()).strip()
    text = KIT_SUFFIX.sub("", text).strip()
    link, first = _key(link_text), _key(link_text.split()[0]) if link_text.split() else ""
    candidates: list[tuple[str, str]] = []
    if " @ " in text:
        title, company = text.rsplit(" @ ", 1)
        candidates.append((company, title))
    for sep in HEADING_SEPS:
        if sep in text:
            a, b = text.split(sep, 1)
            candidates.append((a, b))
            a, b = text.rsplit(sep, 1)
            candidates.append((b, a))
    matches = []
    for company, title in candidates:
        company, title = company.strip(" ,|—–-"), title.strip(" ,|—–-")
        ck = _key(company)
        if ck and title and (link.startswith(ck) or _key(company.split()[0]) == first):
            matches.append((company, title))
    return min(matches, key=lambda m: len(m[0])) if matches else None  # "Vandelay", not "Vandelay, Engineer II"


def kit_split(app_dir: Path, link_text: str) -> tuple[str, str] | None:
    for kit in sorted(app_dir.glob("*application_kit*.md")):
        try:
            for line in kit.read_text(encoding="utf-8").splitlines():
                if line.startswith("# "):
                    return heading_split(line, link_text)
        except OSError:
            continue
    return None


def parse_tracker(twin: Path) -> list[Row]:
    apps = twin / "03_Applications"
    rows: list[Row] = []
    for line in (apps / "TRACKER.md").read_text(encoding="utf-8").splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 7:
            continue
        m = LINK.search(cells[1])
        if m is None:  # header or separator row
            continue
        folder = m.group("target").strip().rstrip("/").replace("\\", "/").split("/")[-1]
        pair = kit_split(apps / folder, m.group("text").strip()) if folder else None
        if pair:
            company, title, how = pair[0], pair[1], "kit"
        else:
            company, title, how = split_by_role_words(m.group("text").strip())
        dm = FOLDER_DATE.match(cells[0]) or FOLDER_DATE.match(folder)
        if dm is None:
            continue
        score = int(cells[4]) if cells[4].strip().isdigit() else None
        status = STATUS_BY_KEY.get(cells[6].casefold())  # "Unknown" or anything else stays unknown
        rows.append(Row(folder, "-".join(dm.groups()), company, title, how, status, score))
    return rows


def captured_at(date: str) -> str:
    y, mo, d = (int(x) for x in date.split("-"))
    return datetime(y, mo, d, 12, 0).astimezone(UTC).isoformat()  # 12:00 local


def run(twin: Path, db_path: Path, apply: bool, out=print) -> dict[str, int]:
    rows = parse_tracker(twin)
    existing: set[str] = set()
    if db_path.exists():
        existing = Repo(db_path).import_keys()
    counts = {"rows": len(rows), "kit": 0, "heuristic": 0, "fallback": 0, "inserted": 0, "skipped": 0}
    repo = None
    if apply:
        migrate(db_path)
        repo = Repo(db_path)
    out("folder | company | title | status -> action")
    for r in rows:
        counts[r.split] += 1
        status = r.status or "Unknown"
        if r.folder in existing:
            action = "skip (already imported)"
            counts["skipped"] += 1
        elif apply and repo is not None:
            at = captured_at(r.date)
            draft = JobDraft(title=r.title, company=r.company, source="twin_import")
            job_id = repo.insert_imported_job(draft, r.folder, at, r.score)
            if job_id is None:
                action = "skip (already imported)"
                counts["skipped"] += 1
            else:
                if r.status is not None:
                    repo.apply_import_status(job_id, r.status, at)
                action = "inserted"
                counts["inserted"] += 1
        else:
            action = "would insert" + (f" and set {r.status}" if r.status else " as Unknown")
        out(f"{r.folder} | {r.company} | {r.title} | {status} -> {action} [{r.split}]")
    out(
        f"{counts['rows']} rows: {counts['kit']} kit-file splits, {counts['heuristic']} heuristic, "
        f"{counts['fallback']} fallback; {counts['inserted']} inserted, {counts['skipped']} skipped"
        + ("" if apply else " (dry run; pass --apply to insert)")
    )
    return counts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--twin", type=Path, default=None, help="Twin folder (default: TWIN_ROOT)")
    ap.add_argument("--apply", action="store_true", help="insert the rows (default is a dry run)")
    ap.add_argument("--db", type=Path, default=None, help="database file (default: the service database)")
    a = ap.parse_args(argv)
    twin = a.twin or (Path(t) if (t := os.environ.get("TWIN_ROOT", "").strip()) else None)
    if twin is None or not (twin / "03_Applications" / "TRACKER.md").is_file():
        print(
            "Cannot find 03_Applications/TRACKER.md: pass --twin <folder> or set TWIN_ROOT.", file=sys.stderr
        )
        return 2
    data = Path(os.environ["CAREER_OS_DATA_DIR"]) if os.environ.get("CAREER_OS_DATA_DIR") else REPO / "data"
    run(twin, a.db or data / "career-os.sqlite", a.apply)
    return 0


if __name__ == "__main__":
    sys.exit(main())
