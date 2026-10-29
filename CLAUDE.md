@AGENTS.md

# Claude-specific notes

- Use plan mode for any multi-file change.
- Prefer the project subagents in `.claude/agents/`: `spec-reviewer`, `code-reviewer`, `truthfulness-auditor`, `test-writer`, `adr-writer`, `docs-keeper`, `latex-fit-checker`, `twin-drift-checker`.
- Project commands: `/project-status`, `/plan-task <task>`, `/spec-check`, `/review-change`, `/new-adr <title>`, `/handoff`. (Named to avoid the built-in `/status`, `/plan` and `/review`.)
- `docs/STATUS.md` is updated at the end of every session that changes project state, via `/handoff` or the `docs-keeper` subagent. Keep it under one screen.
- The Twin folder is connected read-only through `permissions.additionalDirectories` for the one-time import only. Edits to it are denied in `.claude/settings.json`. Never write, move or delete anything there, including via shell commands.
- `profile/` holds personal data. Read it when a task needs it; never quote it into repo files, commit messages or test fixtures.
