---
name: profile-reference
description: How to locate and read rules and personal ground truth (rules/, profile/, and the read-only Twin archive). Use whenever a task needs gate, fit, rubric or resume-standard rules, resume facts, lane bullet banks, gold resumes, or the template.
---
# Profile and rules reference

**Where things are**
- Rules (no personal facts, committed): `rules/` (index in `rules/README.md`).
- Personal ground truth (gitignored): `PROFILE_DIR`, default `profile/` (layout in `profile/README.md`).
- Twin archive (read-only, import only): map in `docs/reference/twin-sources.md`; canonical vs ignore list and known issues in `docs/reference/twin-inventory.md`.

**Steps**
1. Find the concern in `docs/reference/twin-sources.md` to get the repo path.
2. Read the file at run time. If `rules/` or `profile/` is not yet populated, stop and say the import has not happened; do not fall back to Twin silently.
3. Read Twin only for the import or drift checks, and only paths marked canonical. Ignore everything on the ignore list.

**Rules**
- Read, never copy: do not paste rule text, thresholds or resume facts into code, prompts, tests or docs. Reference by path.
- Provenance: quote only from files opened in the current run, verbatim. Never quote from memory, an earlier resume, the template or a lane file's paraphrase of the master.
- Never write, move or delete anything in Twin.
- Never commit or copy `profile/` contents.

**Failure behaviour:** a missing or unreadable file is an error shown to the user, never a reason to guess.
