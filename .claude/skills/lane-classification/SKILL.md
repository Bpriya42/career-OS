---
name: lane-classification
description: Implement or test the deterministic lane classifier (primary + secondary lane from job title and signals). Use for any code or test that picks Role_Variants bullet bank files.
---
# Lane classification

**Source:** `docs/specs/lane-classification.md` (decision table, tie-break, default, synthetic examples). Do not restate the weights elsewhere; load them from the single definition the architecture chooses (planned: `rules/lane-classification.md`).

**Inputs:** title, key signals (lower-cased, joined with a space).

**Steps**
1. Score every lane by the decision table: plain substring matching; "any of" adds once.
2. Primary = highest score; all zero → Agentic. Secondary = next lane with score > 0.
3. Break ties by the lane order in the spec.
4. Map lanes to bullet bank files per the spec.

**Outputs:** primary lane + file, secondary lane + file or none.

**Tests:** every row of the spec's synthetic examples table is a test case, including the tie, the default and the substring false positive. No real job titles from the user's history.

**Failure behaviour:** classification cannot fail; empty input yields the Agentic default. If the spec's open questions (word boundaries, tie-break) get decided, update the spec first.
