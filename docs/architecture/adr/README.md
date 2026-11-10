# Architecture Decision Records

- **One decision per ADR.** File name: `NNNN-short-title.md` (four digits, kebab-case), numbered sequentially from `0001`. `0000-template.md` is the template.
- **Lifecycle:** `Proposed` → `Accepted` → (optionally) `Superseded by NNNN`. Rejected proposals stay with status `Rejected`.
- Never rewrite an accepted ADR's decision. Write a new ADR that supersedes it and update the old one's Status line only.
- An ADR is required before adding a dependency, choosing a framework/store/provider, or changing an architecture-level boundary.

## Index

| ADR | Title | Status |
|---|---|---|
| [0000](0000-template.md) | <Short title> | Proposed | Accepted | Superseded by NNNN | Rejected |
| [0001](0001-stack-python-service-and-mv3-extension.md) | Python service and Chrome MV3 extension | Accepted |
| [0002](0002-profile-folder-and-committed-rules.md) | Profile folder for personal data, rules/*.json for policy | Accepted; amended by 0022 |
| [0003](0003-artifacts-in-data-applications.md) | Artifacts in data/applications/{stem}/ | Accepted |
| [0004](0004-api-key-billing-and-model-tiers.md) | API-key billing and model tiers | Accepted |
| [0005](0005-chrome-only-capture-sites.md) | Chrome only; Greenhouse, Lever, Ashby and JSON-LD capture | Accepted |
| [0006](0006-raw-latex-resume-editing.md) | Raw LaTeX resume editing in v1 | Accepted |
| [0007](0007-closed-outcomes-not-columns.md) | Closed outcomes instead of extra columns | Accepted |
| [0008](0008-whole-word-seniority-gate.md) | Whole-word seniority title gate | Accepted; Senior / Sr. / Snr / Lead now go to review — see 0013 |
| [0009](0009-verdict-rules-and-referral-badge.md) | Verdict rules and referral badge | Superseded by 0015 |
| [0010](0010-first-move-by-company-type.md) | First networking move by company type | Accepted |
| [0011](0011-three-outcome-gates.md) | Three-outcome gates with proof and override | Accepted |
| [0012](0012-provider-neutral-llm.md) | Provider-neutral LLM interface | Accepted |
| [0013](0013-senior-title-review.md) | Senior and Lead titles go to review | Accepted (supersedes the Senior / Sr. / Snr / Lead part of 0008) |
| [0014](0014-capability-range-scoring.md) | Capability range scoring, preferences kept apart | Accepted (supersedes the fit arithmetic in plan §7.5 and the score cutoffs in §7.7) |
| [0015](0015-verdicts-without-referral-block.md) | Six verdicts, outlook beside them, no referral block | Accepted (supersedes 0009) |
| [0016](0016-proof-relevance-and-thin-requirements.md) | Proof relevance and thin requirement lists | Accepted (refines 0014) |
| [0017](0017-web-ui-in-web-shared-code-in.md) | Web UI in `web/`, shared code in `shared/` | Accepted |
| [0018](0018-serve-the-spa-at-app.md) | Serve the SPA at `/app/` | Accepted |
| [0019](0019-session-cookie-for-the-web-ui.md) | Session cookie for the web UI | Accepted |
| [0020](0020-in-house-router-and-polling-hooks.md) | In-house router and polling hooks | Accepted |
| [0021](0021-theme.md) | Theme | Accepted |
| [0022](0022-twin-read-directly-atomic-write-back-with.md) | Twin read directly; atomic write-back with git commits (amends ADR 0002) | Accepted |
| [0023](0023-settings-live-in-sqlite-six-model-groups.md) | Settings live in SQLite; six model groups | Accepted |
| [0024](0024-vendor-career-ops-as-a-pruned-committed.md) | Vendor career-ops as a pruned committed copy | Accepted |
| [0025](0025-bridge-runtime-and-managed-data-root.md) | Bridge runtime and managed data root | Accepted |
| [0026](0026-worker-scheduler-and-task-queue.md) | Worker scheduler and task queue | Accepted |
| [0027](0027-logging-and-error-responses.md) | Logging and error responses | Accepted |
| [0028](0028-obs-package-and-pure-decisions.md) | `obs/` package and pure decisions | Accepted |
| [0029](0029-model-call-tracing-in-one-choke-point.md) | Model-call tracing in one choke point (OBS-1) | Accepted |
| [0030](0030-prompt-registry-obs-2.md) | Prompt registry (OBS-2) | Accepted |
| [0031](0031-decision-log-obs-4.md) | Decision log (OBS-4) | Accepted |
| [0032](0032-feedback-signals-obs-3.md) | Feedback signals (OBS-3) | Accepted |
| [0033](0033-pipeline-events-and-daily-logs-obs-5.md) | Pipeline events and daily logs (OBS-5) | Accepted |
| [0034](0034-privacy-redaction-retention.md) | Privacy, redaction, retention | Accepted |
| [0035](0035-developer-view-and-eval-replay-obs-6.md) | Developer view and eval replay (OBS-6, OBS-7) | Accepted |
| [0036](0036-contracts-first-scaffolding-fake-provider.md) | Contracts-first scaffolding; fake provider | Accepted |
