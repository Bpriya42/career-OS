---
paths:
  - "**/*resume*"
  - "**/*Resume*"
  - "**/*latex*"
  - "**/*.tex"
  - "**/*scorecard*"
  - "**/*kit*"
  - "rules/**"
---
# Resume pipeline

- Never alter factual content to fix LaTeX syntax or fit the page. Fitting only adds or removes verified profile content.
- Rules and facts are read from `rules/` and `profile/` at run time; never copied into code or prompts.
- Before trusting a PDF: the log has no `Undefined control sequence` or `! LaTeX Error`, and PAGE METRICS shows no overflow.
- Truthfulness (Stage 0) fails closed and voids the resume regardless of score.
- Process reference: `docs/reference/resume-build-process.md`; behaviour: `docs/specs/resume-build.md`.
