-- migrate: foreign_keys=off
CREATE TABLE jobs_new (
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
INSERT INTO jobs_new (
  id, title, company, location, work_mode, url, url_norm, dup_key, source, employment_type, signals, jd_text,
  salary_min, salary_max, salary_currency, posted_at, posted_at_date_only, captured_at, company_type, first_move,
  referral_first, column_key, processing_status, status_detail, lane_primary, lane_secondary, gate_results,
  soft_flags, fit_total, fit_breakdown, likelihood_total, likelihood_band, likelihood_json, verdict,
  keyword_coverage, resume_score, truthfulness, rejection_outcome, rejected_from, closed_outcome, closed_at,
  removal_reason, removal_detail, review_reasons, gate_override, stem, notes, updated_at, fit_high,
  title_review_approved, regenerate_request
) SELECT
  id, title, company, location, work_mode, url, url_norm, dup_key, source, employment_type, signals, jd_text,
  salary_min, salary_max, salary_currency, posted_at, posted_at_date_only, captured_at, company_type, first_move,
  referral_first, column_key, processing_status, status_detail, lane_primary, lane_secondary, gate_results,
  soft_flags, fit_total, fit_breakdown, likelihood_total, likelihood_band, likelihood_json, verdict,
  keyword_coverage, resume_score, truthfulness, rejection_outcome, rejected_from, closed_outcome, closed_at,
  removal_reason, removal_detail, review_reasons, gate_override, stem, notes, updated_at, fit_high,
  title_review_approved, regenerate_request
FROM jobs;
DROP TABLE jobs;
ALTER TABLE jobs_new RENAME TO jobs;
CREATE INDEX jobs_column ON jobs(column_key);
CREATE INDEX jobs_status ON jobs(processing_status);
CREATE INDEX jobs_url_norm ON jobs(url_norm);
CREATE INDEX jobs_dup_key ON jobs(dup_key);
CREATE UNIQUE INDEX jobs_import_key ON jobs(import_key) WHERE import_key IS NOT NULL
