INSERT OR IGNORE INTO settings (key, value) SELECT replace(key, '.generation', '.research'), value FROM settings WHERE key IN ('provider.generation', 'model.generation', 'effort.generation');
INSERT OR IGNORE INTO settings (key, value) SELECT replace(key, '.generation', '.kit'), value FROM settings WHERE key IN ('provider.generation', 'model.generation', 'effort.generation');
INSERT OR IGNORE INTO settings (key, value) SELECT replace(key, '.generation', '.resume'), value FROM settings WHERE key IN ('provider.generation', 'model.generation', 'effort.generation');
INSERT OR IGNORE INTO settings (key, value) SELECT replace(key, '.generation', '.audit'), value FROM settings WHERE key IN ('provider.generation', 'model.generation', 'effort.generation');
INSERT OR IGNORE INTO settings (key, value) SELECT replace(key, '.screening', '.outreach'), value FROM settings WHERE key IN ('provider.screening', 'model.screening', 'effort.screening');
DELETE FROM settings WHERE key IN ('provider.generation', 'model.generation', 'effort.generation')
