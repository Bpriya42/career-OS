---
description: End-of-session handoff. Updates docs/STATUS.md and lists uncommitted work.
allowed-tools: Read, Edit, Bash(git status *), Bash(git diff *), Bash(git log *)
---
1. Run `git status` and `git diff --stat`.
2. Update `docs/STATUS.md`: Done, In progress, Next up, Decisions pending, Blockers, and Last updated (today's date + who). Keep it under one screen. Use the `docs-keeper` subagent if specs may also be stale.
3. Reply with: what changed in STATUS, the list of uncommitted files, and anything that should be committed or discarded before the next session.
