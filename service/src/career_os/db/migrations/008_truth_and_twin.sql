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
CREATE INDEX twin_changes_path ON twin_changes(path, created_at);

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
CREATE INDEX gap_contests_job ON gap_contests(job_id, created_at)
