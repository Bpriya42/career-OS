# 0016 — Proof relevance and thin requirement lists

**Status:** Accepted (refines 0014)
**Date:** 2026-11-03

## Context
Rescreening the first four real jobs under scoring v2 showed two gaps.
- **Proof relevance.** Code checked only that a proving quote exists in the fact files, not that it shows the skill, so any real bullet could "prove" any requirement.
- **Thin requirement lists.** Some employers list almost everything under Preferred Qualifications. Home Depot's ML Engineer II had two firm duties and scored 100 on them alone, while its nine preferred items, the real substance of the posting, counted for nothing.

## Decision
- **Proof relevance.** A **Direct** proof must share a skill term with the requirement, ignoring generic words. Plurals and a shared 5-letter stem match, and `rules/scoring.json` `skillAliases` lists accepted stand-ins (e.g. cloud → AWS, Git → PR-based). Otherwise the requirement becomes **Unverified** and widens the range. Transferable proofs are adjacent by definition and are not checked this way. Requirements that name no specific skill pass.
- **Thin lists.** When fewer than `thinBelow` (3) core or supporting requirements remain, preferred items are scored too, at `preferredWeightWhenThin` (0.5). The breakdown records `thin`, and the board says so.
- **Prompt.** The model is told to pick a bullet that names the skill, to read pay ranges stated in the JD text, and the candidate's floor and target.

## Alternatives considered
- **A second model call to judge each proof**: more cost per job for a check that term overlap handles in most cases.
- **Send thin JDs to review**: a thin list is a property of how the posting is written, not a reason to doubt the candidate.

## Consequences
On the four jobs the relevance check passed every real proof, and the Home Depot score moved from 100 to 95–98. Soft-skill requirements proven Direct now need a shared word, or they widen the range. The alias list is policy and may need additions as new JDs come in.
