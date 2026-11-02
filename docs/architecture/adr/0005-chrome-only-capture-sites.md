# 0005 — Chrome only; Greenhouse, Lever, Ashby and JSON-LD capture

**Status:** Accepted
**Date:** 2026-10-29

## Context
Capture must be fast and user-initiated (FR-1, brief §11, Q8–Q9). LinkedIn rarely exposes JSON-LD to logged-in users and its DOM changes often. Plan D6, D7.

## Decision
Support Chrome only in v1. Ship extractors for Greenhouse, Lever and Ashby (JSON-LD first, DOM second), and a generic JSON-LD `JobPosting` extractor for Workday and company career pages, followed by manual fill. No LinkedIn extractor: on LinkedIn the user adds the job manually.

## Alternatives considered
- **Firefox and Edge as well**: more surface for no v1 need.
- **LinkedIn extractor**: brittle, and at odds with the brief's no-scraping stance.

## Consequences
The brief's v1-done test is restated on an ATS page. A LinkedIn extractor later needs its own ADR. `norm_url` still normalises LinkedIn URLs for duplicate detection.
