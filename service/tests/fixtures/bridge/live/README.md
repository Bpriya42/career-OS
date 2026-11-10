Captured 2026-11-10 with the vendored career-ops `scan.mjs --since 3 --json --quiet` against two public boards
(Anthropic on Greenhouse, Spotify on Lever) in a temporary root. Public postings only. `profile.yml` has the
fake name "Alex Example" and 3 years of experience.

- `receipt-dry-run.json`: stdout of the `--dry-run` run (a dry run writes no files).
- `receipt.json`, `pipeline.md`, `portal-health.tsv`, `scan-runs.tsv`, `scan-history.tsv`: the real run.
  `scan-history.tsv` is trimmed to the header, the 2 `added` rows and 8 of the 723 `skipped_*` rows
  (the receipt still says found 762 / filtered 760). Line endings are CRLF, as career-ops writes them.

Findings versus TP section 4.20.4:
1. Receipt keys, history columns and the portal-health layout match.
2. The above-band marker is not in `scan-history.tsv`. In label mode it is the `yrs: <label>` segment of
   the row's `pipeline.md` line ("6+ or equivalent", "3-5", "none stated", "unread"), keyed by URL.
   Above band = lowest stated minimum > `scan.yearsOfExperience` + 1 (career-ops default stretch).
   Hide mode records the dropped rows as `skipped_experience` in the history.
3. `portal-health.tsv` status values are `reachable | empty | unverified_zero | slug_gone | network | auth |
   server | unknown` (not ok/failing). Healthy = `reachable`, `empty`; the rest are failures.
4. `portal` values carry an `-api` suffix (`greenhouse-api`, `lever-api`).
