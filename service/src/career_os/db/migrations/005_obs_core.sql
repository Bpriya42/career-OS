ALTER TABLE llm_calls ADD COLUMN call_uid TEXT;
ALTER TABLE llm_calls ADD COLUMN prompt_id TEXT;
ALTER TABLE llm_calls ADD COLUMN prompt_version TEXT;
ALTER TABLE llm_calls ADD COLUMN prompt_hash TEXT;
ALTER TABLE llm_calls ADD COLUMN run_uid TEXT;
ALTER TABLE llm_calls ADD COLUMN settings_group TEXT;
ALTER TABLE llm_calls ADD COLUMN effort TEXT;
ALTER TABLE llm_calls ADD COLUMN latency_ms INTEGER;
ALTER TABLE llm_calls ADD COLUMN status TEXT NOT NULL DEFAULT 'ok';
ALTER TABLE llm_calls ADD COLUMN error TEXT;
ALTER TABLE llm_calls ADD COLUMN retries INTEGER NOT NULL DEFAULT 0;
ALTER TABLE llm_calls ADD COLUMN subject_type TEXT;
ALTER TABLE llm_calls ADD COLUMN subject_id INTEGER;
ALTER TABLE llm_calls ADD COLUMN twin_hashes TEXT;
ALTER TABLE llm_calls ADD COLUMN payload_path TEXT;
UPDATE llm_calls SET prompt_id = purpose, prompt_version = 'legacy' WHERE prompt_id IS NULL;
UPDATE llm_calls SET subject_type = 'job', subject_id = (SELECT job_id FROM pipeline_runs pr WHERE pr.id = llm_calls.run_id) WHERE run_id IS NOT NULL;
CREATE INDEX llm_calls_prompt ON llm_calls(prompt_id, prompt_version);
CREATE INDEX llm_calls_run_uid ON llm_calls(run_uid);
CREATE INDEX llm_calls_subject ON llm_calls(subject_type, subject_id);
CREATE INDEX llm_calls_status ON llm_calls(status, at);
CREATE UNIQUE INDEX llm_calls_call_uid ON llm_calls(call_uid) WHERE call_uid IS NOT NULL;

CREATE TABLE prompt_versions (
  prompt_id     TEXT NOT NULL,
  version       TEXT NOT NULL,
  hash          TEXT NOT NULL,
  first_used_at TEXT NOT NULL,
  PRIMARY KEY (prompt_id, version)
);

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
CREATE INDEX decision_log_subject ON decision_log(kind, subject_type, subject_id, at);
CREATE INDEX decision_log_dedup ON decision_log(kind, inputs_hash, at);
CREATE INDEX decision_log_overrides ON decision_log(kind, rule_ref) WHERE overridden_to IS NOT NULL;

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
CREATE INDEX feedback_llm_call ON feedback_events(llm_call_id);
CREATE INDEX feedback_decision ON feedback_events(decision_id);
CREATE INDEX feedback_subject ON feedback_events(subject_type, subject_id);
CREATE INDEX feedback_kind ON feedback_events(kind, at);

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
CREATE INDEX pipeline_events_kind ON pipeline_events(source, kind, at);
CREATE INDEX pipeline_events_status ON pipeline_events(status, at);

ALTER TABLE pipeline_runs ADD COLUMN run_uid TEXT;
ALTER TABLE artifacts ADD COLUMN llm_call_id INTEGER REFERENCES llm_calls(id) ON DELETE SET NULL
