# Architecture Decision Records

- **One decision per ADR.** File name: `NNNN-short-title.md` (four digits, kebab-case), numbered sequentially from `0001`. `0000-template.md` is the template.
- **Lifecycle:** `Proposed` → `Accepted` → (optionally) `Superseded by NNNN`. Rejected proposals stay with status `Rejected`.
- Never rewrite an accepted ADR's decision. Write a new ADR that supersedes it and update the old one's Status line only.
- An ADR is required before adding a dependency, choosing a framework/store/provider, or changing an architecture-level boundary.
- Create one with `/new-adr <title>` or the `adr-writer` subagent.
