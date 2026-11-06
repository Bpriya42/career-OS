"""`career-os-verify-latex`: compile the profile's resume template once and report (plan §11.6)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from career_os.domain.page_metrics import parse_page_metrics
from career_os.latex.compile import compile_tex

NOT_FOUND = "pdflatex not found: install TinyTeX and set LATEX_BIN in .env to the full path of pdflatex.exe."


def verify(latex_bin: str | None, template: Path) -> int:
    """Compile `template` in a temp folder with `latex_bin`; print what was found; return an exit code."""
    if not latex_bin or (not Path(latex_bin).is_file() and shutil.which(latex_bin) is None):
        print(NOT_FOUND, file=sys.stderr)
        return 1
    if not template.is_file():
        print(f"{template} is missing. Set TWIN_ROOT in .env or Settings › Twin folder.", file=sys.stderr)
        return 1

    version = subprocess.run(
        [latex_bin, "--version"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ).stdout
    print("pdflatex:", (version.splitlines() or ["(no version output)"])[0])

    with tempfile.TemporaryDirectory() as tmp:
        tex = Path(tmp) / template.name
        shutil.copy2(template, tex)
        result = compile_tex(tex, latex_bin)

    print("pages:", result.pages)
    report = parse_page_metrics(result.log, result.pages)
    print("fill report:", report)
    if result.errors:
        print("COMPILE ERRORS:", *result.errors, sep="\n  ", file=sys.stderr)
    if report is None:
        print("PAGE METRICS line missing from the log.", file=sys.stderr)
    return 0 if result.ok and report is not None else 1


def main() -> None:
    from career_os.config import load_config

    cfg = load_config()
    if cfg.twin_root:
        template = cfg.twin_root / "02_Resume_System/Resume_Template.tex"
    else:
        template = cfg.profile_dir / "rules" / "Resume_Template.tex"
    raise SystemExit(verify(cfg.latex_bin, template))
