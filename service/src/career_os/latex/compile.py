import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

ERROR_LINE = re.compile(r"^(.*Undefined control sequence.*|! LaTeX Error:.*|! .*)$", re.MULTILINE)
PAGES = re.compile(r"Output written on .*?\((\d+) pages?")


@dataclass(frozen=True)
class CompileResult:
    ok: bool
    pdf_path: Path | None
    log: str
    errors: list[str]
    pages: int | None


def compile_tex(tex_path: Path, latex_bin: str, job_name: str | None = None) -> CompileResult:
    name = job_name or tex_path.stem
    args = [
        latex_bin,
        "-interaction=nonstopmode",
        "-halt-on-error",
        "-file-line-error",
        "-no-shell-escape",
        f"-jobname={name}",
        tex_path.name,
    ]

    def once() -> str:
        subprocess.run(
            args,
            cwd=tex_path.parent,
            capture_output=True,
            timeout=60,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        log = tex_path.parent / f"{name}.log"
        return log.read_text(encoding="latin-1") if log.exists() else ""

    log = once()
    if re.search(r"Rerun to get|Label\(s\) may have changed", log):
        log = once()
    errors = [m.group(1).strip() for m in ERROR_LINE.finditer(log)]
    pdf = tex_path.parent / f"{name}.pdf"
    pages = PAGES.search(log)
    return CompileResult(
        not errors and pdf.exists(),
        pdf if pdf.exists() else None,
        log,
        errors,
        int(pages.group(1)) if pages else None,
    )
