---
description: Plan-first flow for a task. Reads the relevant spec and ADRs, proposes a short plan with files to touch, and waits for approval.
argument-hint: <task>
---
Task: $ARGUMENTS

1. Read `docs/STATUS.md`, the spec(s) in `docs/specs/` that cover this task, and any ADRs in `docs/architecture/adr/` it touches.
2. If the spec is ambiguous or silent on something the task needs, list the questions and stop.
3. Otherwise propose a plan of at most 8 steps: files to create or change, the spec statements / FR numbers each step implements, tests to add (per `docs/testing/strategy.md`), and docs to update.
4. Flag anything that needs an ADR (new dependency, architecture change).
5. Do not change any file. Wait for explicit approval.
