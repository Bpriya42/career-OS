---
name: latex-page-fit
description: Compile a resume .tex with pdflatex, check the log for errors, parse PAGE METRICS, compute overflow/fill%/whitespace and apply the overflow/underflow fit loop. Use for any compile, page-fit or log-parsing code or check.
---
# LaTeX page fit

**Source:** `docs/reference/resume-build-process.md` A.6; testable form in `docs/specs/resume-build.md` statements 20–32.

**Inputs:** a `.tex` (with the template's PAGE METRICS `\typeout`), `LATEX_BIN`.

**Steps**
1. Run `pdflatex` from the file's directory (twice if references need it).
2. Grep the `.log` for `Undefined control sequence` and `! LaTeX Error`. Either present → fix LaTeX syntax only, recompile. A PDF existing is not success.
3. Read `=== PAGE METRICS: pagetotal=<X>pt, pagegoal=<Y>pt ===` and compute:
   - `overflow = X > Y` (even if the PDF reports 1 page)
   - `fill% = min(X, Y) / Y`
   - `bottom whitespace (in) = max(0, Y − X) / 72`
4. Save the first compile as `*_draft.pdf` and report pages / fill% / overflow / whitespace.
5. Overflow → drop the oldest optional internship entry first; else remove the lowest-relevance bullet or tighten the wordiest; recompile.
6. Underflow (whitespace > 0.75 in) → add the optional internship, the next relevant verified bullet, lengthen a thin bullet, expand skills, or add certifications; recompile.
7. Repeat until ~95–100% full with no overflow.
8. Cleanup: delete `*.aux`, `*.log`, `*.out`, `*_draft.pdf`, `*_tailoring_passes.md`.

**Floors:** every entry keeps 2–5 bullets (drop the entry rather than leave 1); font ≥ 9pt; margins ≥ 0.3in (larger only as a recorded trade-off).

**Outputs:** final `*_Resume.pdf` (1 page), fill%, and a scorecard format-row update if content changed.

**Failure behaviour:** never change facts to fit; content added or removed comes only from the profile. If no honest fit exists, report the best fit and the trade-off.
