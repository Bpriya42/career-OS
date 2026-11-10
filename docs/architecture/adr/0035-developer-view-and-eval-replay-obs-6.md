# 0035 — Developer view and eval replay (OBS-6, OBS-7)

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

- `api/dev.py`, read-only except "mark golden"; every endpoint returns `403 {"detail": "Developer view is off. Turn it on in Settings.", "code": "dev_disabled"}` unless `settings["dev.enabled"] == "true"`. Endpoints in §4.19.
- Eval cases: `eval/cases/<prompt_id>/<case_id>.json` (git-ignored: personal content) + `eval_cases` row.

```json
{
  "caseId": "resume-2026-11-20-0007",
  "promptId": "resume", "promptVersion": "12", "sourceLlmCallId": 512,
  "inputs": { "system": "…", "user": "…", "schema": "ResumeOut" },
  "approvedOutput": { "…": "the output after Priya's edits" },
  "notes": "golden: Cohere Health"
}
```

- `scripts/eval_replay.py --prompt resume [--version 13] [--model claude-opus-5-5] [--limit N] [--yes]`: loads cases → estimates cost (each case's original input/output tokens × the target model's price) → prints the estimate and waits for `y` (unless `--yes`) → refuses when the estimate exceeds the remaining monthly cap → replays through `Llm` with `Subject("eval")` and one `run_uid` → prints a table of metric deltas (schema-valid %, Stage 0 pass %, mean score where applicable, mean edit distance to the approved output, mean cost, p50 latency).
