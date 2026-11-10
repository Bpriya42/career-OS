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
CREATE INDEX worker_tasks_status ON worker_tasks(status, requested_at);
CREATE INDEX worker_tasks_kind ON worker_tasks(kind, requested_at);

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
CREATE INDEX scan_runs_started ON scan_runs(started_at);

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
CREATE INDEX scan_results_run ON scan_results(scan_run_id);
CREATE INDEX scan_results_group ON scan_results(triage_group, created_at);
CREATE INDEX scan_results_company ON scan_results(company_id);

ALTER TABLE jobs ADD COLUMN company_id INTEGER REFERENCES companies(id) ON DELETE SET NULL;
ALTER TABLE jobs ADD COLUMN scan_result_id INTEGER REFERENCES scan_results(id) ON DELETE SET NULL
