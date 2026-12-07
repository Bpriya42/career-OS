-- index contact_events_contact
CREATE INDEX contact_events_contact ON contact_events(contact_id, at);

-- index contact_steps_contact
CREATE INDEX contact_steps_contact ON contact_steps(contact_id, seq_no);

-- index contact_steps_due
CREATE INDEX contact_steps_due ON contact_steps(status, due_at);

-- index contacts_company
CREATE INDEX contacts_company ON contacts(company_id);

-- index contacts_linkedin
CREATE UNIQUE INDEX contacts_linkedin ON contacts(linkedin_url_norm) WHERE linkedin_url_norm IS NOT NULL;

-- index contacts_status
CREATE INDEX contacts_status ON contacts(status);

-- index decision_log_dedup
CREATE INDEX decision_log_dedup ON decision_log(kind, inputs_hash, at);

-- index decision_log_overrides
CREATE INDEX decision_log_overrides ON decision_log(kind, rule_ref) WHERE overridden_to IS NOT NULL;

-- index decision_log_subject
CREATE INDEX decision_log_subject ON decision_log(kind, subject_type, subject_id, at);

-- index feedback_decision
CREATE INDEX feedback_decision ON feedback_events(decision_id);

-- index feedback_kind
CREATE INDEX feedback_kind ON feedback_events(kind, at);

-- index feedback_llm_call
CREATE INDEX feedback_llm_call ON feedback_events(llm_call_id);

-- index feedback_subject
CREATE INDEX feedback_subject ON feedback_events(subject_type, subject_id);

-- index gap_contests_job
CREATE INDEX gap_contests_job ON gap_contests(job_id, created_at);

-- index jobs_column
CREATE INDEX jobs_column ON jobs(column_key);

-- index jobs_dup_key
CREATE INDEX jobs_dup_key ON jobs(dup_key);

-- index jobs_import_key
CREATE UNIQUE INDEX jobs_import_key ON jobs(import_key) WHERE import_key IS NOT NULL;

-- index jobs_status
CREATE INDEX jobs_status ON jobs(processing_status);

-- index jobs_url_norm
CREATE INDEX jobs_url_norm ON jobs(url_norm);

-- index llm_calls_at
CREATE INDEX llm_calls_at ON llm_calls(at);

-- index llm_calls_call_uid
CREATE UNIQUE INDEX llm_calls_call_uid ON llm_calls(call_uid) WHERE call_uid IS NOT NULL;

-- index llm_calls_prompt
CREATE INDEX llm_calls_prompt ON llm_calls(prompt_id, prompt_version);

-- index llm_calls_run_uid
CREATE INDEX llm_calls_run_uid ON llm_calls(run_uid);

-- index llm_calls_status
CREATE INDEX llm_calls_status ON llm_calls(status, at);

-- index llm_calls_subject
CREATE INDEX llm_calls_subject ON llm_calls(subject_type, subject_id);

-- index pipeline_events_kind
CREATE INDEX pipeline_events_kind ON pipeline_events(source, kind, at);

-- index pipeline_events_status
CREATE INDEX pipeline_events_status ON pipeline_events(status, at);

-- index scan_results_company
CREATE INDEX scan_results_company ON scan_results(company_id);

-- index scan_results_group
CREATE INDEX scan_results_group ON scan_results(triage_group, created_at);

-- index scan_results_run
CREATE INDEX scan_results_run ON scan_results(scan_run_id);

-- index scan_runs_started
CREATE INDEX scan_runs_started ON scan_runs(started_at);

-- index stage_events_job
CREATE INDEX stage_events_job ON stage_events(job_id, at);

-- index triggers_armed
CREATE INDEX triggers_armed ON triggers(status, type);

-- index twin_changes_path
CREATE INDEX twin_changes_path ON twin_changes(path, created_at);

-- index worker_tasks_kind
CREATE INDEX worker_tasks_kind ON worker_tasks(kind, requested_at);

-- index worker_tasks_status
CREATE INDEX worker_tasks_status ON worker_tasks(status, requested_at);

-- table artifacts
CREATE TABLE artifacts (
  id          INTEGER PRIMARY KEY,
  job_id      INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  kind        TEXT NOT NULL CHECK (kind IN ('kit','tex','pdf','scorecard','research')),
  version     INTEGER NOT NULL,
  path        TEXT NOT NULL,             -- relative to data/
  origin      TEXT NOT NULL CHECK (origin IN ('generated','manual_edit','regenerated')),
  sha256      TEXT NOT NULL,
  created_at  TEXT NOT NULL, llm_call_id INTEGER REFERENCES llm_calls(id) ON DELETE SET NULL,
  UNIQUE (job_id, kind, version)
);

-- table campaign_members
CREATE TABLE campaign_members (
  campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
  contact_id   INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  source       TEXT NOT NULL DEFAULT 'manual',
  added_at     TEXT NOT NULL,
  PRIMARY KEY (campaign_id, contact_id)
);

-- table campaigns
CREATE TABLE campaigns (
  id          INTEGER PRIMARY KEY,
  name        TEXT NOT NULL,
  goal        TEXT NOT NULL DEFAULT '',
  sequence    TEXT NOT NULL,
  daily_cap   INTEGER,
  status      TEXT NOT NULL DEFAULT 'active',
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);

-- table companies
CREATE TABLE companies (
  id               INTEGER PRIMARY KEY,
  name             TEXT NOT NULL,
  name_norm        TEXT NOT NULL UNIQUE,
  tier             TEXT NOT NULL DEFAULT 'B',
  careers_url      TEXT NOT NULL DEFAULT '',
  api_url          TEXT,
  provider         TEXT,
  enabled          INTEGER NOT NULL DEFAULT 1,
  health           TEXT NOT NULL DEFAULT 'unknown',
  health_reason    TEXT,
  failing_since    TEXT,
  last_checked_at  TEXT,
  source           TEXT NOT NULL DEFAULT 'manual',
  notes            TEXT NOT NULL DEFAULT '',
  created_at       TEXT NOT NULL,
  updated_at       TEXT NOT NULL
);

-- table company_suggestions
CREATE TABLE company_suggestions (
  id             INTEGER PRIMARY KEY,
  name           TEXT NOT NULL,
  name_norm      TEXT NOT NULL,
  kind           TEXT NOT NULL,
  detail         TEXT NOT NULL,
  status         TEXT NOT NULL DEFAULT 'new',
  first_seen_at  TEXT NOT NULL,
  updated_at     TEXT NOT NULL,
  UNIQUE (kind, name_norm)
);

-- table connections_imports
CREATE TABLE connections_imports (
  id             INTEGER PRIMARY KEY,
  file_sha       TEXT NOT NULL,
  read_count     INTEGER NOT NULL,
  matched_count  INTEGER NOT NULL,
  imported_at    TEXT NOT NULL
);

-- table contact_events
CREATE TABLE contact_events (
  id          INTEGER PRIMARY KEY,
  contact_id  INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  kind        TEXT NOT NULL,
  detail      TEXT NOT NULL DEFAULT '{}',
  ref_type    TEXT,
  ref_id      INTEGER,
  at          TEXT NOT NULL
);

-- table contact_steps
CREATE TABLE contact_steps (
  id                 INTEGER PRIMARY KEY,
  contact_id         INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  job_id             INTEGER REFERENCES jobs(id) ON DELETE CASCADE,
  campaign_id        INTEGER REFERENCES campaigns(id) ON DELETE CASCADE,
  kind               TEXT NOT NULL,
  seq_no             INTEGER NOT NULL DEFAULT 0,
  due_at             TEXT,
  status             TEXT NOT NULL DEFAULT 'scheduled',
  draft_text         TEXT,
  draft_llm_call_id  INTEGER REFERENCES llm_calls(id) ON DELETE SET NULL,
  sent_text          TEXT,
  sent_at            TEXT,
  char_limit         INTEGER,
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL
);

-- table contact_tags
CREATE TABLE contact_tags (
  contact_id  INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  tag         TEXT NOT NULL,
  PRIMARY KEY (contact_id, tag)
);

-- table contacts
CREATE TABLE "contacts" (
  id                 INTEGER PRIMARY KEY,
  name               TEXT NOT NULL,
  title              TEXT NOT NULL DEFAULT '',
  company            TEXT NOT NULL DEFAULT '',
  profile_url        TEXT NOT NULL DEFAULT '',
  notes              TEXT NOT NULL DEFAULT '',
  status             TEXT NOT NULL DEFAULT 'later'
                     CHECK (status IN ('later','ready','note_sent','connected','replied','warm','referral_asked','referred')),
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL,
  linkedin_url_norm  TEXT,
  company_id         INTEGER REFERENCES companies(id) ON DELETE SET NULL,
  source             TEXT NOT NULL DEFAULT 'manual',
  why_them           TEXT NOT NULL DEFAULT '',
  email              TEXT NOT NULL DEFAULT '',
  last_contacted_at  TEXT,
  in_connections     INTEGER NOT NULL DEFAULT 0,
  connected_on       TEXT,
  woke_reason        TEXT,
  woke_at            TEXT,
  seq_campaign_id    INTEGER REFERENCES campaigns(id) ON DELETE SET NULL,
  seq_job_id         INTEGER REFERENCES jobs(id) ON DELETE SET NULL,
  CHECK (seq_campaign_id IS NULL OR seq_job_id IS NULL)
);

-- table decision_log
CREATE TABLE decision_log (
  id             INTEGER PRIMARY KEY,
  kind           TEXT NOT NULL,
  subject_type   TEXT,
  subject_id     INTEGER,
  inputs         TEXT NOT NULL,
  inputs_hash    TEXT NOT NULL,
  rule_ref       TEXT NOT NULL,
  result         TEXT NOT NULL,
  result_key     TEXT NOT NULL,
  overridden_to  TEXT,
  overridden_at  TEXT,
  at             TEXT NOT NULL
);

-- table feedback_events
CREATE TABLE feedback_events (
  id             INTEGER PRIMARY KEY,
  kind           TEXT NOT NULL,
  llm_call_id    INTEGER REFERENCES llm_calls(id) ON DELETE SET NULL,
  decision_id    INTEGER REFERENCES decision_log(id) ON DELETE SET NULL,
  subject_type   TEXT,
  subject_id     INTEGER,
  run_uid        TEXT,
  detail         TEXT,
  diff           TEXT,
  edit_distance  REAL,
  at             TEXT NOT NULL
);

-- table gap_contests
CREATE TABLE gap_contests (
  id               INTEGER PRIMARY KEY,
  job_id           INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  resume_line_id   INTEGER REFERENCES resume_lines(id) ON DELETE SET NULL,
  gap_key          TEXT,
  gap_text         TEXT NOT NULL,
  what_you_did     TEXT NOT NULL,
  where_ref        TEXT NOT NULL,
  proof_url        TEXT,
  result           TEXT NOT NULL,
  matched_path     TEXT,
  matched_text     TEXT,
  proposed_text    TEXT,
  reason           TEXT,
  run_uid          TEXT NOT NULL,
  twin_change_id   INTEGER REFERENCES twin_changes(id) ON DELETE SET NULL,
  created_at       TEXT NOT NULL,
  resolved_at      TEXT
);

-- table job_contacts
CREATE TABLE job_contacts (
  job_id     INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE, role TEXT NOT NULL DEFAULT 'other', why TEXT NOT NULL DEFAULT '', added_at TEXT,
  PRIMARY KEY (job_id, contact_id)
);

-- table jobs
CREATE TABLE "jobs" (
  id                  INTEGER PRIMARY KEY,
  title               TEXT NOT NULL,
  company             TEXT NOT NULL,
  location            TEXT NOT NULL DEFAULT '',
  work_mode           TEXT NOT NULL DEFAULT 'unknown' CHECK (work_mode IN ('remote','hybrid','onsite','unknown')),
  url                 TEXT NOT NULL DEFAULT '',
  url_norm            TEXT NOT NULL DEFAULT '',
  dup_key             TEXT NOT NULL,
  source              TEXT NOT NULL,
  employment_type     TEXT NOT NULL DEFAULT '',
  signals             TEXT NOT NULL DEFAULT '',
  jd_text             TEXT NOT NULL DEFAULT '',
  salary_min          INTEGER,
  salary_max          INTEGER,
  salary_currency     TEXT,
  posted_at           TEXT,
  posted_at_date_only INTEGER NOT NULL DEFAULT 0,
  captured_at         TEXT NOT NULL,
  company_type        TEXT CHECK (company_type IN ('seed_series_a','growth','big_tech','other') OR company_type IS NULL),
  first_move          TEXT,
  referral_first      INTEGER NOT NULL DEFAULT 0,
  column_key          TEXT NOT NULL DEFAULT 'queue'
                      CHECK (column_key IN ('queue','to_apply','applied','screening','interview','offer','rejected','removed')),
  processing_status   TEXT NOT NULL DEFAULT 'awaiting_screening',
  status_detail       TEXT,
  lane_primary        TEXT,
  lane_secondary      TEXT,
  gate_results        TEXT,
  soft_flags          TEXT,
  fit_total           INTEGER,
  fit_breakdown       TEXT,
  likelihood_total    INTEGER,
  likelihood_band     TEXT,
  likelihood_json     TEXT,
  verdict             TEXT,
  keyword_coverage    INTEGER,
  resume_score        INTEGER,
  truthfulness        TEXT CHECK (truthfulness IN ('PASS','FAIL') OR truthfulness IS NULL),
  rejection_outcome   TEXT CHECK (rejection_outcome IN ('rejected_direct','rejected_after_screen','rejected_after_interview') OR rejection_outcome IS NULL),
  rejected_from       TEXT,
  closed_outcome      TEXT CHECK (closed_outcome IN ('accepted','withdrew','closed_business_needs') OR closed_outcome IS NULL),
  closed_at           TEXT,
  removal_reason      TEXT,
  removal_detail      TEXT,
  review_reasons      TEXT,
  gate_override       INTEGER NOT NULL DEFAULT 0,
  stem                TEXT UNIQUE,
  notes               TEXT NOT NULL DEFAULT '',
  updated_at          TEXT NOT NULL,
  fit_high            INTEGER,
  title_review_approved INTEGER NOT NULL DEFAULT 0,
  regenerate_request  TEXT,
  offer_outcome       TEXT,
  offer_decided_at    TEXT,
  import_key          TEXT,
  import_status       TEXT
, company_id INTEGER REFERENCES companies(id) ON DELETE SET NULL, scan_result_id INTEGER REFERENCES scan_results(id) ON DELETE SET NULL);

-- table llm_calls
CREATE TABLE llm_calls (
  id                  INTEGER PRIMARY KEY,
  run_id              INTEGER REFERENCES pipeline_runs(id) ON DELETE SET NULL,
  provider            TEXT NOT NULL DEFAULT 'anthropic',
  model               TEXT NOT NULL,
  purpose             TEXT NOT NULL,
  input_tokens        INTEGER NOT NULL,
  output_tokens       INTEGER NOT NULL,
  cache_read_tokens   INTEGER NOT NULL DEFAULT 0,
  cache_write_tokens  INTEGER NOT NULL DEFAULT 0,
  web_searches        INTEGER NOT NULL DEFAULT 0,
  cost_usd            REAL NOT NULL,
  stop_reason         TEXT,
  at                  TEXT NOT NULL
, call_uid TEXT, prompt_id TEXT, prompt_version TEXT, prompt_hash TEXT, run_uid TEXT, settings_group TEXT, effort TEXT, latency_ms INTEGER, status TEXT NOT NULL DEFAULT 'ok', error TEXT, retries INTEGER NOT NULL DEFAULT 0, subject_type TEXT, subject_id INTEGER, twin_hashes TEXT, payload_path TEXT);

-- table pipeline_events
CREATE TABLE pipeline_events (
  id            INTEGER PRIMARY KEY,
  source        TEXT NOT NULL,
  kind          TEXT NOT NULL,
  status        TEXT NOT NULL,
  duration_ms   INTEGER,
  subject_type  TEXT,
  subject_id    INTEGER,
  task_id       INTEGER,
  detail        TEXT,
  at            TEXT NOT NULL
);

-- table pipeline_runs
CREATE TABLE pipeline_runs (
  id              INTEGER PRIMARY KEY,
  job_id          INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  kind            TEXT NOT NULL CHECK (kind IN ('screening','generation','rescore','regenerate_section')),
  step            TEXT,                  -- research | kit | resume | audit | compile | fit | score | autofix | finalize
  status          TEXT NOT NULL CHECK (status IN ('running','succeeded','failed','paused')),
  error           TEXT,
  outputs         TEXT,                  -- JSON: stored output of each completed step, for Retry-from-step
  profile_hashes  TEXT,                  -- JSON {relPath: sha256} of every file loaded
  started_at      TEXT NOT NULL,
  finished_at     TEXT
, run_uid TEXT);

-- table prompt_versions
CREATE TABLE prompt_versions (
  prompt_id     TEXT NOT NULL,
  version       TEXT NOT NULL,
  hash          TEXT NOT NULL,
  first_used_at TEXT NOT NULL,
  PRIMARY KEY (prompt_id, version)
);

-- table resume_lines
CREATE TABLE resume_lines (
  id           INTEGER PRIMARY KEY,
  artifact_id  INTEGER NOT NULL REFERENCES artifacts(id) ON DELETE CASCADE,
  line_no      INTEGER NOT NULL,
  section      TEXT NOT NULL,
  text         TEXT NOT NULL,
  class        TEXT NOT NULL,
  source_path  TEXT,
  source_text  TEXT,
  diff         TEXT,
  numbers_ok   INTEGER NOT NULL DEFAULT 1,
  resolution   TEXT,
  created_at   TEXT NOT NULL,
  UNIQUE (artifact_id, line_no)
);

-- table scan_results
CREATE TABLE scan_results (
  id                  INTEGER PRIMARY KEY,
  scan_run_id         INTEGER REFERENCES scan_runs(id) ON DELETE SET NULL,
  url                 TEXT NOT NULL,
  url_norm            TEXT NOT NULL UNIQUE,
  listing_key         TEXT,
  fingerprint         TEXT,
  title               TEXT NOT NULL,
  company             TEXT NOT NULL,
  company_id          INTEGER REFERENCES companies(id) ON DELETE SET NULL,
  location            TEXT NOT NULL DEFAULT '',
  portal              TEXT NOT NULL DEFAULT '',
  posted_at           TEXT,
  first_seen          TEXT NOT NULL,
  trust_score         REAL,
  trust_flags         TEXT,
  co_status           TEXT NOT NULL,
  triage_group        TEXT NOT NULL,
  triage_decision_id  INTEGER REFERENCES decision_log(id) ON DELETE SET NULL,
  signals             TEXT NOT NULL DEFAULT '{}',
  job_id              INTEGER REFERENCES jobs(id) ON DELETE SET NULL,
  dismissed_at        TEXT,
  restored_at         TEXT,
  created_at          TEXT NOT NULL
);

-- table scan_runs
CREATE TABLE scan_runs (
  id              INTEGER PRIMARY KEY,
  task_id         INTEGER REFERENCES worker_tasks(id) ON DELETE SET NULL,
  trigger         TEXT NOT NULL,
  status          TEXT NOT NULL,
  exit_code       INTEGER,
  receipt         TEXT,
  scanned         INTEGER NOT NULL DEFAULT 0,
  found           INTEGER NOT NULL DEFAULT 0,
  filtered        INTEGER NOT NULL DEFAULT 0,
  duplicates      INTEGER NOT NULL DEFAULT 0,
  added           INTEGER NOT NULL DEFAULT 0,
  closed_dropped  INTEGER NOT NULL DEFAULT 0,
  board_errors    INTEGER NOT NULL DEFAULT 0,
  stderr_tail     TEXT,
  duration_ms     INTEGER,
  started_at      TEXT NOT NULL,
  finished_at     TEXT
);

-- table schema_migrations
CREATE TABLE schema_migrations (id INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL);

-- table settings
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);

-- table stage_events
CREATE TABLE stage_events (
  id                INTEGER PRIMARY KEY,
  job_id            INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  from_column       TEXT,
  to_column         TEXT NOT NULL,
  at                TEXT NOT NULL,
  actor             TEXT NOT NULL CHECK (actor IN ('user','system')),
  rejection_outcome TEXT,
  closed_outcome    TEXT,
  reason            TEXT,
  note              TEXT
);

-- table triggers
CREATE TABLE triggers (
  id            INTEGER PRIMARY KEY,
  contact_id    INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  type          TEXT NOT NULL,
  params        TEXT NOT NULL DEFAULT '{}',
  status        TEXT NOT NULL DEFAULT 'armed',
  fired_at      TEXT,
  fired_ref     TEXT,
  decision_id   INTEGER REFERENCES decision_log(id) ON DELETE SET NULL,
  created_at    TEXT NOT NULL
);

-- table twin_changes
CREATE TABLE twin_changes (
  id          INTEGER PRIMARY KEY,
  path        TEXT NOT NULL,
  source      TEXT NOT NULL,
  section     TEXT,
  summary     TEXT NOT NULL,
  before_sha  TEXT,
  after_sha   TEXT NOT NULL,
  diff        TEXT NOT NULL,
  job_id      INTEGER REFERENCES jobs(id) ON DELETE SET NULL,
  git_commit  TEXT,
  git_status  TEXT NOT NULL,
  created_at  TEXT NOT NULL
);

-- table worker_tasks
CREATE TABLE worker_tasks (
  id            INTEGER PRIMARY KEY,
  kind          TEXT NOT NULL,
  args          TEXT NOT NULL DEFAULT '{}',
  status        TEXT NOT NULL DEFAULT 'queued',
  attempts      INTEGER NOT NULL DEFAULT 0,
  error         TEXT,
  result        TEXT,
  requested_by  TEXT NOT NULL DEFAULT 'user',
  requested_at  TEXT NOT NULL,
  started_at    TEXT,
  finished_at   TEXT
);

