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

-- index stage_events_job
CREATE INDEX stage_events_job ON stage_events(job_id, at);

-- index twin_changes_path
CREATE INDEX twin_changes_path ON twin_changes(path, created_at);

-- table artifacts
CREATE TABLE artifacts (
  id          INTEGER PRIMARY KEY,
  job_id      INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  kind        TEXT NOT NULL CHECK (kind IN ('kit','tex','pdf','scorecard','research')),
  version     INTEGER NOT NULL,
  path        TEXT NOT NULL,             -- relative to data/
  origin      TEXT NOT NULL CHECK (origin IN ('generated','manual_edit','regenerated')),
  sha256      TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  UNIQUE (job_id, kind, version)
);

-- table contacts
CREATE TABLE contacts (
  id          INTEGER PRIMARY KEY,
  name        TEXT NOT NULL,
  title       TEXT NOT NULL DEFAULT '',
  company     TEXT NOT NULL DEFAULT '',
  profile_url TEXT NOT NULL DEFAULT '',
  notes       TEXT NOT NULL DEFAULT '',
  status      TEXT NOT NULL DEFAULT 'not_contacted'
              CHECK (status IN ('not_contacted','messaged','replied','referral_committed')),
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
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
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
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
);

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

