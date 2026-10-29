# profile/ — private, local only

Everything in this folder except this README is gitignored. It holds personal data and must never be committed, copied into fixtures, logged or screenshotted.

Expected contents (filled by the one-time import from Twin; see `docs/reference/twin-inventory.md`):

| Path | What it is |
|---|---|
| `Master_Resume.md` | Verified fact bank; the only source of facts about me |
| `Role_Variants/Role_1..7_*.md` | Bullet bank per lane |
| `Gold_Resumes/` | Resumes that produced real outcomes (calibration) |
| `Resume_Template.tex` | Layout only; never a source of content |
| `thresholds.md` | Personal values used by the rules: salary floor, location scope, work-authorization facts, graduation date |

The tracker reads these at run time from `PROFILE_DIR` (default `./profile`).
