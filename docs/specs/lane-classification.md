# Spec: Lane classification

Covers: brief Appendix A.3. Reference implementation: `getRoleType` in `05_Dashboard/AppsScript_v2/Prompts.html` (Twin). The weights below were checked against it on 2026-10-28 and match exactly.

## Purpose
Deterministically classify a job into one primary lane and at most one secondary lane, which selects the bullet bank file(s) for the resume.

## Inputs
- Job title and key signals. Text = `lowercase(title) + " " + lowercase(signals)`.
- No model call. Same input always gives the same output.

## Behaviour
1. All lane scores start at 0.
2. "contains X" means X is a substring of the text (plain substring, no word boundaries).
3. "any of" adds the points once if at least one term matches; it does not add per term.
4. Apply every row of the decision table; rows are independent and additive.
5. Primary = the lane with the highest score. If every score is 0, primary = Agentic AI Engineer.
6. Secondary = the highest-scoring other lane with score > 0, or none.
7. **Tie-break:** among equal scores, the earlier lane in this order wins: Agentic, AI/ML, Full Stack AI, Applied/GenAI, SWE, Research, Data. (This is the reference implementation's key order with a stable sort; the brief does not state it.)
8. Output: primary lane + file, secondary lane + file or none.

## Decision table
| # | Lane | Condition | Points |
|---|---|---|---|
| R1 | Research Engineer | any of "research scientist", "applied scientist", "research engineer", "research assistant" | +3 |
| R2 | Research Engineer | contains "research" AND (contains "engineer" OR contains "scientist") | +2 |
| R3 | Research Engineer | any of "publication", "paper", "phd" | +1 |
| A1 | Agentic AI Engineer | any of "agentic", "multi-agent", "multi agent", "langgraph", "autonomous agent" | +3 |
| A2 | Agentic AI Engineer | any of "ai agent", "rag", "retrieval-augmented", "tool-use", "tool use" | +1 |
| M1 | AI/ML Engineer | any of "machine learning engineer", "ml engineer", "ai/ml", "ai / ml", "aiml", "llm engineer" | +3 |
| M2 | AI/ML Engineer | contains "machine learning" AND contains "engineer" | +2 |
| M3 | AI/ML Engineer | any of "deep learning", "pytorch", "tensorflow", "model training", "mlops" | +1 |
| G1 | Applied / GenAI Engineer | any of "applied ai", "generative ai", "gen ai", "genai" | +3 |
| G2 | Applied / GenAI Engineer | any of "large language model", "foundation model", "prompt engineering" | +1 |
| F1 | Full Stack AI Engineer | (contains "full stack" OR contains "full-stack") AND any of "ai", "llm", "genai", "agent", "machine learning" | +3 |
| S1 | Software Engineer (Full Stack) | any of "software engineer", "software developer", "swe", "sde" | +3 |
| S2 | Software Engineer (Full Stack) | any of "full stack", "full-stack", "frontend", "front-end", "backend", "back-end" | +1 |
| D1 | Data Engineer | any of "data engineer", "data pipeline", "etl", "airflow", "data platform", "data warehouse" | +3 |

| Lane | Bullet bank file (in `profile/Role_Variants/`) |
|---|---|
| Agentic AI Engineer | `Role_1_Agentic_AI_Engineer.md` |
| AI/ML Engineer | `Role_2_AIML_Engineer.md` |
| Full Stack AI Engineer | `Role_3_FullStack_AI_Engineer.md` |
| Applied / GenAI Engineer | `Role_4_Applied_GenAI_Engineer.md` |
| Software Engineer (Full Stack) | `Role_5_Software_Engineer_FullStack.md` |
| Research Engineer | `Role_6_Research_Engineer.md` |
| Data Engineer | `Role_7_Data_Engineer.md` |

Section order follows the lane: research-leaning lanes put PUBLICATION above PROJECTS; SWE, full-stack and shipping/FDE-style Agentic lanes put PROJECTS first; a lane file's own Preference line wins when present.

## Synthetic examples (signals empty unless shown)
| Title | Signals | Scores > 0 | Primary | Secondary |
|---|---|---|---|---|
| Agentic AI Engineer | | Agentic 3 | Agentic | none |
| Machine Learning Engineer | | AI/ML 5 | AI/ML | none |
| Software Engineer, Full Stack | | SWE 4 | SWE | none |
| Full Stack AI Engineer | | Full Stack AI 3, SWE 1 | Full Stack AI | SWE |
| Research Scientist, PhD | | Research 6 | Research | none |
| Data Engineer | | Data 3 | Data | none |
| Generative AI Engineer | | Applied 3 | Applied/GenAI | none |
| Machine Learning Engineer, Data Pipelines | | AI/ML 5, Data 3 | AI/ML | Data |
| Applied AI Software Engineer | | Applied 3, SWE 3 (tie) | Applied/GenAI | SWE |
| Platform Engineer | langgraph, rag | Agentic 4 | Agentic | none |
| SDE II | | SWE 3 | SWE | none |
| Product Designer | | none | Agentic (default) | none |
| Full Stack Developer, Maintenance Team | | Full Stack AI 3, SWE 1 | Full Stack AI (false positive) | SWE |

## Edge cases
- Substring false positives are part of current behaviour: "ai" in "maintenance", "rag" in "storage", "swe" in "answer", "etl" in words containing it. Reproduce them unless the user changes the rule (open question 1).
- Empty title and signals: Agentic default.
- Mixed case and punctuation: lower-casing only; punctuation is not stripped.

## Acceptance criteria
- **Given** every row of the examples table, **when** classified, **then** primary and secondary match exactly.
- **Given** "Applied AI Software Engineer", **when** classified, **then** primary is Applied/GenAI by tie-break.
- **Given** a title matching no rule, **when** classified, **then** primary is Agentic and secondary is none.

## Open questions
1. Keep plain-substring matching (and its false positives) or move to word-boundary matching?
2. Confirm the tie-break order in rule 7 as intended behaviour.
3. "Key signals" is not a captured field in FR-2: add it, or derive signals from the JD text?
