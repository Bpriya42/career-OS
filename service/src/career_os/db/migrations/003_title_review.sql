-- Senior / Lead titles are held for review before any model call. Approving one sets this flag,
-- and the next screening passes the title gate instead of holding the job again.
ALTER TABLE jobs ADD COLUMN title_review_approved INTEGER NOT NULL DEFAULT 0;
