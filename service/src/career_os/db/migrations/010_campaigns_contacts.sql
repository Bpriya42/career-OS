-- migrate: foreign_keys=off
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
CREATE TABLE contacts_new (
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
INSERT INTO contacts_new (id, name, title, company, profile_url, notes, status, created_at, updated_at, source)
SELECT id, name, title, company, profile_url, notes,
  CASE status WHEN 'not_contacted' THEN 'ready' WHEN 'messaged' THEN 'note_sent'
              WHEN 'replied' THEN 'replied' WHEN 'referral_committed' THEN 'referred' ELSE 'ready' END,
  created_at, updated_at, 'manual'
FROM contacts;
DROP TABLE contacts;
ALTER TABLE contacts_new RENAME TO contacts;
CREATE UNIQUE INDEX contacts_linkedin ON contacts(linkedin_url_norm) WHERE linkedin_url_norm IS NOT NULL;
CREATE INDEX contacts_company ON contacts(company_id);
CREATE INDEX contacts_status ON contacts(status)
