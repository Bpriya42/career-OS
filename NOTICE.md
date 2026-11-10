# NOTICE

career-OS reuses code and text from **career-ops** (https://github.com/career-ops-hq/career-ops), pinned to
commit `35b7c5315837478ae35316429669a954923ccd6b` (version 1.38.0).

Copyright (c) 2026 Santiago Fernández de Valderrama, MIT licence.
The full licence text is kept unchanged in [`vendor/career-ops/LICENSE`](vendor/career-ops/LICENSE).

How career-OS uses it (docs/product_brief_v2.md §5, §7):

- **RUN**: the file is copied unchanged into `vendor/career-ops/` and called as a Node subprocess by the bridge.
- **PORT**: the logic is rewritten in TypeScript or Python; the header of each ported file names its source path and commit.
- **ADAPT**: prompt text or writing rules are rewritten for career-OS; the header names its source path and commit.
- **Reference**: read for behaviour and config keys only; nothing is copied into career-OS code.

"planned" means the career-OS file is not built yet; its work package sets the final path.

| career-ops source (@ `35b7c53`) | Mode | career-OS file that uses it |
|---|---|---|
| `scan.mjs`, `providers/`, `lib/`, `title-keywords.mjs`, `classify-tier.mjs`, `jd-years.mjs` | RUN | `service/src/career_os/bridge/scripts.py` (planned) |
| `liveness-api.mjs`, `liveness-browser.mjs`, `liveness-core.mjs`, `check-liveness.mjs` | RUN | `service/src/career_os/bridge/scripts.py` (planned) |
| `detect-reposts.mjs`, `listing-fingerprint.mjs` | RUN | `service/src/career_os/bridge/scripts.py` (planned) |
| `verify-portals.mjs`, `audit-portals.mjs`, `validate-portals.mjs`, `dead-boards.mjs` | RUN | `service/src/career_os/bridge/scripts.py` (planned) |
| `linkedin-import.mjs`, `lib/linkedin-import.mjs` | RUN | `service/src/career_os/bridge/scripts.py` (planned) |
| `discover-ats.mjs`, `discover-new-companies.mjs`, `company-funded.mjs` | RUN | `service/src/career_os/bridge/scripts.py` (planned) |
| `linkedin-join.mjs` | RUN | `service/src/career_os/bridge/scripts.py` (planned) |
| `fetch-jd.mjs` | PORT (TypeScript) | extension capture code (planned) |
| `lib/linkedin-url.mjs` | PORT (TypeScript) | extension capture code (planned) |
| `prepare-application.mjs`, `web/src/lib/apply/option-match.mjs`, `submit-guard.mjs`, `resume-label.mjs`, `upload-name.mjs`, `url-guard.mjs`, `greenhouse.ts`, `diagnose.ts` | PORT (TypeScript, extension) | `extension/src/` apply helpers (planned) |
| `application-answers.mjs`, `match-star.mjs` | PORT (Python) | answer bank and story matching under `service/src/career_os/domain/` (planned) |
| `story-provenance-check.mjs` | PORT (Python) | `service/src/career_os/domain/provenance.py` (extended; planned) |
| `contact-lookup.mjs` | PORT (Python) | `service/src/career_os/domain/contacts.py` (planned) |
| `followup-cadence.mjs`, `followup-seed.mjs` | PORT (Python) | `service/src/career_os/domain/followups.py` (planned) |
| `reply-matcher.mjs`, `invite-match.mjs`, `ics-interview.mjs`, `contact-extract.mjs`, `paste-reply.mjs` | PORT (Python) | `service/src/career_os/domain/replies.py` (planned) |
| `funnel-stages.mjs`, `stats.mjs`, `calibrate.mjs`, `analyze-patterns.mjs`, `skip-blockers.mjs`, `upskill.mjs`, `weekly-digest.mjs`, `rejection-latency.mjs` | PORT (Python, selectively) | insights code under `service/src/career_os/domain/` (planned) |
| `modes/oferta.md` (Block G), `modes/triage.md` | ADAPT | `service/src/career_os/domain/triage.py` and prompts under `service/src/career_os/prompts/` (planned) |
| `modes/contacto.md`, `modes/followup.md`, `modes/email.md`, `modes/cover.md`, `modes/apply.md`, `modes/reply-watch.md`, `modes/interview/debrief.md`, `modes/_writing.md` | ADAPT | prompts under `service/src/career_os/prompts/` (planned) |
| `voice-dna.template.md` (repo root; not in the vendored set, read from upstream when adapted) | ADAPT | prompts under `service/src/career_os/prompts/` (planned) |
| `docs/AUTOMATION.md` §2, `docs/APPLY_AUTOFILL.md`, `docs/LINKEDIN_JOIN.md`, `templates/portals.example.yml` | Reference | none (read for behaviour and config keys) |
| `LICENSE` | Kept | `vendor/career-ops/LICENSE` |
