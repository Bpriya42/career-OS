---
name: jd-analysis
description: Analyse a job description - separate must-haves from company marketing, detect OR-groups, bonus items and soft/stakeholder asks, and extract hard-gate failures with the exact JD line. Use for screening, evidence mapping and ATS keyword maps.
---
# JD analysis

**Sources:** `docs/reference/resume-build-process.md` A.4 (keyword-map scoring rules); `rules/resume-standards.md` §4a "What counts as a must-have"; gate definitions in `rules/hard-gates-and-soft-flags.md`.

**Inputs:** JD text (or the extracted JD from the URL; if neither exists, say so and use only available fields).

**Steps**
1. Split the JD into clauses. Only clauses addressed to the applicant are requirements; company and product marketing sentences never are.
2. Classify each requirement: must-have (required / "what you bring" / hard requirement) or bonus (nice-to-have / preferred / "a plus" / additional).
3. Group OR-alternatives ("A, B, or C", "A or similar") into one requirement.
4. Tag soft / stakeholder asks (customer-facing, workshops, discovery, demos, communication, travel) for the companion table.
5. Check each hard gate; on failure record `GATE FAILED: <gate> — <exact JD line>`, quoting the line verbatim.
6. Build the keyword map: 15–25 verbatim must-have keywords; denominator = must-haves only; bonus in a separate table.

**Outputs:** must-have list (with OR-groups), bonus list, soft-ask list, gate results with quoted lines, keyword list.

**Failure behaviour:** never invent requirements; ambiguous gate lines ("preferred") do not fail a gate. Tests use synthetic JDs only.
