---
name: adr-and-spec-writing
description: How to write ADRs and behaviour specs in this repo (template, numbering, lifecycle, behaviour-not-implementation). Use when creating or editing anything in docs/architecture/adr/ or docs/specs/.
---
# ADR and spec writing

**ADRs** — rules in `docs/architecture/adr/README.md`, template `docs/architecture/adr/0000-template.md`.
1. One decision per ADR, next number, `NNNN-short-title.md`.
2. Sections: Context (cite FRs/specs) / Decision / Alternatives considered / Consequences / Status.
3. Status: Proposed → Accepted → Superseded by NNNN (or Rejected). Never rewrite an accepted decision; supersede it.
4. Required before adding a dependency or choosing a framework, store or provider.

**Specs** — format in `docs/specs/README.md`.
1. Sections: Purpose · Inputs · Behaviour (numbered, testable) · States and transitions · Edge cases · Acceptance criteria (Given/When/Then) · Open questions.
2. Behaviour only: no framework, library, database or provider names.
3. Label the FR numbers covered; reference rule files by path instead of restating rule tables.
4. Change the spec in the same commit as the behaviour it describes.
5. Ambiguity goes in Open questions, not into invented behaviour.

**Outputs:** a file that a test-writer can turn into tests without asking questions.
