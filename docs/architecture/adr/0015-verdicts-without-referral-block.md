# 0015 — Six verdicts, outlook beside them, no referral block

**Status:** Accepted (supersedes 0009)
**Date:** 2026-11-03

## Context
0009 planned "Apply only with referral" for older big-tech postings, "Skip" for 2+ Missing must-haves, and a numeric interview likelihood that mixed capability with access and competition. A strong fit could be told to wait for a referral (the November 2 kit scored 93 and said referral-only). Source: the scoring proposal in Twin `01_Profile`, discussed with the user 2026-11-03.

## Decision
`domain/likelihood.py` decides one of **Apply now / Apply as a stretch / Apply after a specific fix / Verify before applying / Keep as backup / Skip** from eligibility, the capability range and preferences only. The first matching rule wins:
1. A confirmed gate failure, unsupported central work, or capability high below the floor → **Skip**.
2. An open eligibility question, no checkable requirement, or a range crossing a cutoff → **Verify before applying**.
3. A preference outside the user's limits → **Keep as backup**.
4. Must-have coverage below target and closable from real bullets → **Apply after a specific fix**.
5. Low end at or above the pass cutoff → **Apply now**.
6. Otherwise → **Apply as a stretch**.

Access (cold / contact identified / conversation active / referral committed) is a badge, labelled **Referral helpful** on the board. A qualitative **screening outlook** (favorable / mixed / difficult / unknown, with reasons) is shown beside the verdict and never changes it. Freshness stays urgency only.

## Alternatives considered
- **Keep the referral-first rule**: lets networking block credible applications.
- **Numeric likelihood**: looks precise without calibration data.

## Consequences
The verdict has no access, referral or freshness input, and a test pins that. The big-tech first move becomes "apply, and pursue a referral in parallel". The `referral_first` column is kept for the badge.
