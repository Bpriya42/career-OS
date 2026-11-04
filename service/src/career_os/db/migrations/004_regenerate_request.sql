-- Regenerate (FR-15): 'all' or a section name while a confirmed regeneration is pending or retrying.
-- The worker never replaces a manual edit unless this is set (plan §11.5, §14 task 4.3).
ALTER TABLE jobs ADD COLUMN regenerate_request TEXT
