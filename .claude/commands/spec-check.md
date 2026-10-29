---
description: Check the current diff, or a named plan, against the product brief and behaviour specs using the spec-reviewer subagent.
argument-hint: [plan file or description]
---
Use the `spec-reviewer` subagent on: $ARGUMENTS

If no argument is given, review the current diff (`git diff` plus `git diff --staged`). Relay its findings as-is, most severe first, then say whether the change can proceed.
