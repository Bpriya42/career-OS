CREATE TABLE contact_tags (
  contact_id  INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  tag         TEXT NOT NULL,
  PRIMARY KEY (contact_id, tag)
);
CREATE TABLE campaign_members (
  campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
  contact_id   INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  source       TEXT NOT NULL DEFAULT 'manual',
  added_at     TEXT NOT NULL,
  PRIMARY KEY (campaign_id, contact_id)
);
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
CREATE INDEX contact_steps_due ON contact_steps(status, due_at);
CREATE INDEX contact_steps_contact ON contact_steps(contact_id, seq_no);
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
CREATE INDEX triggers_armed ON triggers(status, type);
CREATE TABLE contact_events (
  id          INTEGER PRIMARY KEY,
  contact_id  INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  kind        TEXT NOT NULL,
  detail      TEXT NOT NULL DEFAULT '{}',
  ref_type    TEXT,
  ref_id      INTEGER,
  at          TEXT NOT NULL
);
CREATE INDEX contact_events_contact ON contact_events(contact_id, at);
CREATE TABLE connections_imports (
  id             INTEGER PRIMARY KEY,
  file_sha       TEXT NOT NULL,
  read_count     INTEGER NOT NULL,
  matched_count  INTEGER NOT NULL,
  imported_at    TEXT NOT NULL
);
ALTER TABLE job_contacts ADD COLUMN role TEXT NOT NULL DEFAULT 'other';
ALTER TABLE job_contacts ADD COLUMN why TEXT NOT NULL DEFAULT '';
ALTER TABLE job_contacts ADD COLUMN added_at TEXT
