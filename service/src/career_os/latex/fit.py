"""Compile and page-fit loop (plan §11.4, Appendix A.6).

draft compile → PAGE METRICS → at most `maxFitIterations` model edits (syntax fix, overflow or underflow
actions), each checked in code before it is accepted → final compile as {stem}_Resume → build junk deleted.
The model never changes the preamble (restored by code) and never adds a line that fails verification.
"""

import re
import subprocess
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from career_os.domain.page_metrics import FillReport, parse_page_metrics
from career_os.domain.truth import added_line_problems
from career_os.domain.verify import normalise
from career_os.latex.checks import BEGIN, restore_preamble, static_checks
from career_os.latex.compile import CompileResult, compile_tex
from career_os.rules import PageFitRules

JUNK = ("*.aux", "*.log", "*.out", "*_draft.pdf", "*_tailoring_passes.md")


class LatexUnavailable(Exception):
    """pdflatex missing or timed out: the step fails and Retry is offered (§20)."""


@dataclass(frozen=True)
class EditRequest:
    n: int  # 1-based iteration
    kind: str  # syntax | overflow | underflow
    tex: str
    report: str
    errors: list[str]


@dataclass
class FitResult:
    ok: bool
    tex: str
    claims: list[dict]
    report: FillReport | None
    draft: FillReport | None
    iterations: int
    changed: bool  # content changed during fitting (Stage 0 code checks must run again)
    detail: str = ""
    rejected: list[str] = field(default_factory=list)  # edits the code refused, and why

    def summary(self) -> dict:
        return {
            "ok": self.ok,
            "iterations": self.iterations,
            "changed": self.changed,
            "detail": self.detail,
            "rejected": self.rejected,
            "report": asdict(self.report) if self.report else None,
            "draft": asdict(self.draft) if self.draft else None,
        }


def describe(r: FillReport | None) -> str:
    if r is None:
        return "no PAGE METRICS line in the log"
    state = "overflow" if r.overflow else f"{r.bottom_whitespace_in:.2f} in empty at the bottom"
    return (
        f"pagetotal={r.pagetotal_pt:.1f}pt, pagegoal={r.pagegoal_pt:.1f}pt, {r.pages} page(s), "
        f"fill {r.fill:.1%}, {state}"
    )


Compiler = Callable[[Path, str], CompileResult]  # (tex path, job name) → result


def run_compile(path: Path, latex_bin: str | None, job_name: str, compiler: Compiler | None) -> CompileResult:
    """One pdflatex run (or the injected fake). Missing or timed-out pdflatex → LatexUnavailable."""
    if compiler is not None:  # tests without pdflatex inject a fake that writes a log and a PDF
        return compiler(path, job_name)
    if not latex_bin:
        raise LatexUnavailable("pdflatex not found — set LATEX_BIN")
    try:
        return compile_tex(path, latex_bin, job_name)
    except FileNotFoundError as e:
        raise LatexUnavailable("pdflatex not found — set LATEX_BIN") from e
    except subprocess.TimeoutExpired as e:
        raise LatexUnavailable("pdflatex timed out") from e


def _content(tex: str) -> str:
    """Letters and digits of the body: a syntax fix may change commands and escapes, never words."""
    body = tex.split(BEGIN, 1)[-1]
    return re.sub(r"[^A-Za-z0-9]", "", re.sub(r"\\[a-zA-Z]+", "", body))


def fit_loop(
    tex: str,
    claims: list[dict],
    *,
    folder: Path,
    stem: str,
    latex_bin: str | None,
    rules: PageFitRules,
    template: str,
    fact_files: dict[str, str],
    ask_edit: Callable[[EditRequest], object],
    compiler: Compiler | None = None,
) -> FitResult:
    """`ask_edit` returns a FitEdit-like object: action, tex and changes (text, source, added)."""
    tex_path = folder / f"{stem}_Resume.tex"
    draft_name = f"{stem}_Resume_draft"
    claims = [dict(c) for c in claims]
    draft: FillReport | None = None
    report: FillReport | None = None
    changed, rejected = False, []
    try:
        for i in range(rules.maxFitIterations + 1):
            tex_path.write_text(tex, encoding="utf-8", newline="\n")
            res = run_compile(tex_path, latex_bin, draft_name, compiler)
            report = parse_page_metrics(res.log, res.pages, rules.underflowInches)
            if i == 0:
                draft = report
            if (
                res.ok
                and report
                and report.pages == 1
                and not report.overflow
                and report.fill >= rules.minFill
            ):
                final = run_compile(tex_path, latex_bin, f"{stem}_Resume", compiler)
                report = parse_page_metrics(final.log, final.pages, rules.underflowInches) or report
                if not final.ok:
                    return FitResult(False, tex, claims, report, draft, i, changed, "final compile failed")
                return FitResult(True, tex, claims, report, draft, i, changed, rejected=rejected)
            if i == rules.maxFitIterations:
                break
            kind = (
                "syntax" if not res.ok else "overflow" if report is None or report.overflow else "underflow"
            )
            edit = ask_edit(EditRequest(i + 1, kind, tex, describe(report), res.errors))
            new_tex = restore_preamble(edit.tex, template)
            problem = _check_edit(kind, tex, new_tex, edit, template, rules, fact_files)
            if problem:
                rejected.append(f"iteration {i + 1}: {problem}")
                continue
            if kind != "syntax":
                changed = True
                claims = _apply_changes(claims, edit.changes)
            tex = new_tex
        return FitResult(
            False,
            tex,
            claims,
            report,
            draft,
            rules.maxFitIterations,
            changed,
            f"could not reach 95–100% fill: {describe(report)}",
            rejected,
        )
    finally:
        cleanup(folder)


def _check_edit(kind, old_tex, new_tex, edit, template, rules: PageFitRules, fact_files) -> str | None:
    problems = static_checks(new_tex, template, rules.minBulletsPerEntry, rules.maxBulletsPerEntry)
    if problems:
        return "; ".join(problems)
    if kind == "syntax":
        return None if _content(new_tex) == _content(old_tex) else "syntax fix changed the content"
    if new_tex == old_tex:
        return "edit changed nothing"
    for c in edit.changes:
        if c.added:
            p = added_line_problems(c.text, c.sourceQuote, c.sourceFile, fact_files)
            if p:
                return p
    return None


def _apply_changes(claims: list[dict], changes) -> list[dict]:
    out = list(claims)
    for c in changes:  # one claim per line taken off (a line can appear twice)
        if not c.added:
            hit = next((x for x in out if normalise(x["resumeText"]) == normalise(c.text)), None)
            if hit is not None:
                out.remove(hit)
    out += [
        {"resumeText": c.text, "sourceQuote": c.sourceQuote, "sourceFile": c.sourceFile}
        for c in changes
        if c.added
    ]
    return out


def cleanup(folder: Path) -> None:
    """A.6 step 5: delete build junk; the artifact files stay."""
    for pattern in JUNK:
        for p in folder.glob(pattern):
            p.unlink(missing_ok=True)
