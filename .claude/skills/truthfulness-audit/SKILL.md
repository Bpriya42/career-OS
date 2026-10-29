---
name: truthfulness-audit
description: Stage 0 truthfulness check for a generated or edited resume - every claim, number, tool and date must trace to a verbatim line in a ground-truth file opened in the run. Use after generation, after manual edits, and when testing the gate.
---
# Truthfulness audit (Stage 0)

**Source:** Stage 0 in `rules/resume-scoring-rubric.md`; provenance rule in `docs/reference/resume-build-process.md` A.10.

**Inputs:** the resume (`.tex` or text), the list of ground-truth files opened in the run (`profile/Master_Resume.md`, the lane file(s)), the scorecard.

**Steps**
1. Extract every atomic claim: bullet facts, numbers, tools/skills, titles, employers, dates, GPAs, publications.
2. For each, find a supporting line in an opened ground-truth file. The template, gold resumes and earlier resumes do not count.
3. Fail on: no supporting line; a number that differs or is rounded up; inflated scope; a skill absent from ground truth; stretched dates; a permanently removed bullet reappearing; a missing or rescaled GPA; a non-peer-reviewed item under PUBLICATION.
4. Fail closed: an unreadable file or an uncheckable claim is a FAIL.

**Output format (exact)**
- `PASS`
- or one line per failure: `FAIL — <claim> — <location in resume> — <reason>`

**Failure behaviour:** a FAIL voids the resume regardless of score; the card is not promoted. Use the `truthfulness-auditor` subagent for an independent check. Examples and tests use synthetic ground truth only.
