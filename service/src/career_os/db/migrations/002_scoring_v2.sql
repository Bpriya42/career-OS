-- Scoring v2: capability is a range (fit_total = low end, fit_high = high end).
ALTER TABLE jobs ADD COLUMN fit_high INTEGER;

-- New routing cutoffs. Values the user changed in Settings are left alone.
UPDATE settings SET value = '75' WHERE key = 'fit.passCutoff' AND value = '60';
UPDATE settings SET value = '55' WHERE key = 'fit.reviewBandFloor' AND value = '50';
