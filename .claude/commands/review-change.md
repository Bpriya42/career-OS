---
description: Review the current diff with the code-reviewer and spec-reviewer subagents (privacy, rule duplication, silent failures, spec conformance).
---
Run the `code-reviewer` and `spec-reviewer` subagents on the current diff (`git diff` plus `git diff --staged`).

Merge their findings into one list, most severe first, removing duplicates. End with a one-line verdict: ready to commit, or what must change first. Do not fix anything unless asked.
