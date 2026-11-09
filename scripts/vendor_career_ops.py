"""Vendor career-ops at a pinned commit (TP ADR-0024). Usage:
    uv run --project service python scripts/vendor_career_ops.py --commit 35b7c53 [--tests]
Downloads the tarball into a fresh temp dir, extracts with tarfile's 'data' filter, copies the kept set into
vendor/career-ops/, writes VENDOR.json. Never runs anything from the archive."""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

KEEP_DIRS = ["lib", "providers", "plugins", "modes", "templates", "config", "web/src/lib/apply"]
KEEP_ROOT_GLOBS = ["*.mjs", "*.json", "LICENSE", "package-lock.json", ".nvmrc"]  # *.json: scripts read tracker-aliases.json etc.
KEEP_DOCS = "docs/*.md"
URL = "https://codeload.github.com/career-ops-hq/career-ops/tar.gz/{commit}"
REPO = "career-ops-hq/career-ops"

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor" / "career-ops"
TESTS_DEST = ROOT / "vendor" / "career-ops-tests"


def fail(message: str) -> "None":
    print(message, file=sys.stderr)
    raise SystemExit(1)


def resolve_commit(short: str) -> str:
    if shutil.which("gh") is None:
        fail("The GitHub command line tool (gh) is not installed, so the commit cannot be resolved to a full sha.")
    res = subprocess.run(
        ["gh", "api", f"repos/{REPO}/commits/{short}", "--jq", ".sha"], capture_output=True, text=True
    )
    sha = res.stdout.strip()
    if res.returncode != 0 or len(sha) != 40:
        fail(f"Could not resolve commit {short} in {REPO}.")
    return sha


def download(url: str, dest: Path) -> Path:
    target = dest / "archive.tar.gz"
    with urllib.request.urlopen(url, timeout=120) as resp, target.open("wb") as out:  # noqa: S310 - fixed https URL
        shutil.copyfileobj(resp, out)
    return target


def extract(archive: Path, dest: Path) -> Path:
    with tarfile.open(archive, "r:gz") as tf:
        tf.extractall(dest, filter="data")
    tops = [p for p in dest.iterdir() if p.is_dir()]
    if len(tops) != 1:
        fail("The archive did not have exactly one top-level folder.")
    return tops[0]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def kept_files(src: Path) -> list[Path]:
    """Relative paths (to src) of every kept regular file. Symlinks are never kept."""
    out: set[Path] = set()
    for p in src.iterdir():
        if p.is_file() and not p.is_symlink() and any(fnmatch.fnmatch(p.name, g) for g in KEEP_ROOT_GLOBS):
            out.add(p.relative_to(src))
    for d in KEEP_DIRS:
        base = src / d
        if base.is_dir():
            out.update(
                p.relative_to(src)
                for p in base.rglob("*")
                if p.is_file() and not p.is_symlink() and "node_modules" not in p.parts
            )
    for p in (src / "docs").glob(Path(KEEP_DOCS).name) if (src / "docs").is_dir() else []:
        if p.is_file() and not p.is_symlink():
            out.add(p.relative_to(src))
    return sorted(out, key=lambda p: p.as_posix())


def clear_vendor() -> None:
    if not VENDOR.exists():
        return
    for child in VENDOR.iterdir():
        if child.name == "node_modules":
            continue
        shutil.rmtree(child) if child.is_dir() else child.unlink()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--commit", required=True, help="short or full commit sha")
    ap.add_argument("--tests", action="store_true", help="also extract tests/ into vendor/career-ops-tests/")
    args = ap.parse_args(argv)

    sha = resolve_commit(args.commit)
    work = Path(tempfile.mkdtemp(prefix="career-ops-vendor-"))
    try:
        archive = download(URL.format(commit=sha), work)
        (work / "x").mkdir()
        src = extract(archive, work / "x")
        files = kept_files(src)
        if not any(f.as_posix() == "LICENSE" for f in files) or not any(f.as_posix() == "scan.mjs" for f in files):
            fail("The archive is missing scan.mjs or LICENSE; nothing was changed.")

        clear_vendor()
        VENDOR.mkdir(parents=True, exist_ok=True)
        manifest: dict[str, str] = {}
        for rel in files:
            dst = VENDOR / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src / rel, dst)
            manifest[rel.as_posix()] = sha256(dst)
        version = json.loads((VENDOR / "package.json").read_text(encoding="utf-8")).get("version", "")
        data = {
            "repo": REPO,
            "commit": sha,
            "version": version,
            "fetchedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "files": manifest,
        }
        (VENDOR / "VENDOR.json").write_bytes((json.dumps(data, indent=2) + "\n").encode("utf-8"))

        if args.tests:
            if TESTS_DEST.exists():
                shutil.rmtree(TESTS_DEST)
            tsrc = src / "tests"
            if tsrc.is_dir():
                shutil.copytree(tsrc, TESTS_DEST, symlinks=False)
        print(f"Vendored {len(manifest)} files from {REPO}@{sha[:7]} (version {version}).")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
