# Privacy (applies everywhere)

- No personal data in code, fixtures, tests, snapshots, logs, comments, commit messages or screenshots: no resume content, real employers, GPAs, visa or work-authorization details, contacts, salary history.
- Never read `profile/` or the Twin folder into anything that gets committed. Never `git add -f` inside `profile/`.
- Fake-data conventions: companies `Acme Robotics`, `Globex AI`, `Initech Labs`; people `Jane Testcase`, `Sam Example`; emails `@example.com`; URLs `https://example.com/jobs/...`; JDs written for the test.
- Tests read only the synthetic ground-truth set, never the real profile.
- Logs must not print JD-plus-profile prompts, resume text or contact details; log ids and statuses instead.
- Secrets only via environment variables; never echo them.
