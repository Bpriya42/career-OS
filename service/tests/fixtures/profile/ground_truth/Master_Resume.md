# Alex Example — Master Resume (synthetic fixture)

## Experience

### Globex Labs — Software Engineer (Jan 2025 – Present)
- Built a retrieval-augmented support assistant in Python and FastAPI that answered 1,200 tickets per week.
- Cut p95 API latency from 840 ms to 310 ms by adding a Redis cache in front of the search service.
- Wrote an evaluation harness with 250 labelled questions that caught 3 regressions before release.
- Moved 14 batch jobs onto a shared task queue, lowering monthly compute spend by 22%.
- Reviewed 60 pull requests a quarter and wrote the team's API style guide.

### Globex Labs — Machine Learning Intern (Jun 2024 – Aug 2024)
- Fine-tuned a small text classifier in PyTorch that routed 9 ticket categories at 91% accuracy.
- Labelled 1,500 support tickets with two teammates to build the classifier's training set.
- Presented the routing results to 25 support agents and collected feedback in 4 user studies.

### Acme Robotics — Software Engineering Intern (May 2023 – Aug 2023)
- Ported a sensor-logging pipeline from cron scripts to Airflow, reducing failed nightly runs by 40%.
- Added a React dashboard showing robot battery health across 18 test units.
- Wrote 35 unit tests for the logging pipeline and documented its on-call runbook.

## Projects

### Agent Sandbox (github.com/alex-example/agent-sandbox)
- Built a LangGraph agent that plans and runs 5 kinds of shell tasks inside Docker sandboxes.
- Logged every tool call to PostgreSQL and replayed 300 runs to compare 3 prompt versions.
- Wrote 120 pytest cases covering tool errors, timeouts and retries.

### ETL Toy (github.com/alex-example/etl-toy)
- Wrote an Airflow DAG that loads 2 million rows of public transit data into PostgreSQL every night.
- Added data-quality checks that flag missing stops and duplicate trips before each load.
- Published the DAG with a setup guide that 3 classmates used to run it on their own laptops.

## Education
- B.S. Computer Science, Example State University, 2024
- GPA 3.7 / 4.0
- Coursework: Machine Learning, Distributed Systems, Databases

## Skills
Python, TypeScript, FastAPI, React, PostgreSQL, Airflow, PyTorch, LangGraph, Docker
