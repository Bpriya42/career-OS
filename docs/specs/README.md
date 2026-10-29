# Behaviour specs

One spec per product area, derived from `docs/product_brief.md` §6–§7. Specs describe **behaviour only**: no frameworks, libraries, databases or providers.

Each spec has: Purpose · Inputs · Behaviour (numbered, testable) · States and transitions · Edge cases · Acceptance criteria (Given/When/Then) · Open questions.

| Spec | FRs / brief sections |
|---|---|
| [board-and-stages.md](board-and-stages.md) | §6.1, §6.3, FR-1–FR-8, FR-16, FR-18 |
| [screening-and-scoring.md](screening-and-scoring.md) | §7.3, FR-9, FR-18a |
| [application-generation.md](application-generation.md) | §7.4, FR-10–FR-15 |
| [resume-build.md](resume-build.md) | Appendix A (A.2–A.9) |
| [lane-classification.md](lane-classification.md) | Appendix A.3 |
| [rejection-outcomes-and-reporting.md](rejection-outcomes-and-reporting.md) | §6.2, FR-17, FR-19, FR-20 |

Rule content (gate lists, rubric weights, thresholds) is referenced by path in `rules/` and `profile/`, not restated, except the lane weights, which the brief requires as an exact decision table.

Changing behaviour means changing the spec in the same commit.
