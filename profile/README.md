# profile/ — personal ground truth (never committed)

Everything in this folder except this README is gitignored and blocked by the pre-commit guard. It holds the facts and prose rules the service reads at the start of every pipeline run (plan §5), so editing a file here changes behaviour on the next run.

## Layout

```
profile/
├── README.md                    # this file (the only committed file)
├── IMPORT_MANIFEST.json         # written by the import script: source paths + sha256
├── settings.json                # personal thresholds and labels (from rules/profile-settings.template.json)
├── ground_truth/
│   ├── Master_Resume.md
│   ├── role_variants/Role_1_Agentic_AI_Engineer.md … Role_7_Data_Engineer.md
│   └── gold_resumes/…
├── rules/
│   ├── candidate_archetype.md
│   ├── Resume_Standards.md
│   ├── Resume_Scoring_Rubric.md
│   └── Resume_Template.tex      # must contain the PAGE METRICS \typeout line
└── networking/                  # kept for a later outreach phase; not read by v1 code
    ├── Networking_Strategy.md
    └── Outreach_Message_Frames.md
```

## Owner: one-time import from Twin

Set `TWIN_ROOT` in `.env`, then from the repo root:

```bash
uv run --project service python scripts/import_twin.py
```

The script copies only the allowlist in plan §5.3, never writes to Twin, and records a sha256 for every source file in `IMPORT_MANIFEST.json`. It skips files that already exist; pass `--force` to overwrite. If `settings.json` is missing it is created from the template.

After importing:

1. Fill in `profile/settings.json` (name, salary floor and target, metros, work authorisation, `availableFrom`).
2. Update the stale graduation and work-authorisation lines in `profile/rules/candidate_archetype.md`.
3. Update its verdict table to match decision D14 (plan §7.6).
4. Check that everything loads:

   ```bash
   cd service && uv run career-os-check-profile
   ```

## Everyone else: use the synthetic profile

Do not import real data. Copy the synthetic "Alex Example" fixture instead:

```bash
cp -r service/tests/fixtures/profile/. profile/
```
