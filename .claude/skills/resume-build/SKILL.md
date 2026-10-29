---
name: resume-build
description: Implement, test or review anything in the resume pipeline (application kit, tailoring passes A/B/C, assemble, score gate, compile and page-fit). Use for any change touching resume generation.
---
# Resume build

**Sources (read these; do not restate them)**
- Process, authoritative: `docs/reference/resume-build-process.md` (Appendix A).
- Testable behaviour: `docs/specs/resume-build.md`; card-level behaviour: `docs/specs/application-generation.md`.
- Rules: `rules/resume-standards.md`, `rules/resume-scoring-rubric.md`. Facts: `profile/` (see `profile-reference` skill).

**Inputs:** job + JD, kit (keyword map, soft-ask table, proof links), lane file(s), master resume, gold resumes, template, threshold.

**Steps**
1. Phase 1 kit (stop on `GATE FAILED`).
2. Phase 2: Pass A (lane bullets, ATS wording), Pass B (master sweep + transferable soft sweep), Pass C (gold calibration), assemble, score gate (Stage 0 first; fix lowest below threshold; one auto-fix for weak XYZ/verbs).
3. Phase 3: compile and fit (use the `latex-page-fit` skill), then cleanup.

**Outputs:** exactly four deliverables (kit, `.tex`, 1-page PDF, scorecard); pass tables in chat only.

**Hard rules**
- Never change factual content while fixing LaTeX syntax or fitting the page. Fitting may only add or remove verified profile content.
- Truthfulness fails closed (use the `truthfulness-audit` skill / `truthfulness-auditor` subagent).
- Rules are loaded at run time, never copied into code or prompts.
- Tests use the synthetic ground-truth set only.

**Failure behaviour:** any unrecoverable step leaves the job visible with `generation failed — retry`; a below-threshold or Stage 0 FAIL result is never promoted to To Apply.
