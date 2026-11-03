# 0009 — Verdict rules and referral badge

**Status:** Superseded by 0015
**Date:** 2026-10-29

## Context
The user's apply strategy depends on posting freshness, company type and warm paths (user, 2026-10-29). Plan D14, D15.

## Decision
Skip (Long-shot, or 2+ Missing must-haves) wins over everything. A posting within `verdict.freshPostingHours` (24) is **Apply now**. Older big-tech or high-profile AI-lab postings need a referral first unless one is committed; other companies need one only when likelihood is Low and no contact has replied. "Apply only with referral" does not hold the job back: the resume is generated and the card reaches To Apply with a **Get referral first** badge.

## Alternatives considered
- **Hold referral-first jobs before generation**: delays a resume the user will need anyway.
- **Score-only verdict**: ignores the freshness and referral strategy the user follows.

## Consequences
The full order lives in `domain/likelihood.py` (plan §7.6) with golden tests. The verdict table in `profile/rules/candidate_archetype.md` must be updated by the user to match.
