# Department presentation outline (15 minutes + questions)

| # | Slide | Content | Time |
|---|---|---|---|
| 1 | Title | Project name, name, program, advisor | 0:20 |
| 2 | The problem | HRRP lowers payments for excess readmissions; CMS data is split across inconsistent files; administrators cannot write SQL | 1:00 |
| 3 | What I built | One-line description; the system architecture diagram | 1:00 |
| 4 | Data | 5 CMS datasets, CCN join, star schema diagram, row counts | 1:30 |
| 5 | Data quality | 52 automated checks in 6 categories; "tests of the tests"; real-data results and warnings explained | 1:30 |
| 6 | The assistant | Agent loop with two tools; schema from database comments; RAG with citations | 1:30 |
| 7 | Safety | Three guardrail layers; a blocked DELETE example | 0:45 |
| 8 | **Live demo** | 2 data questions + 1 definition (fallback: the demo video) | 2:30 |
| 9 | Evaluation method | 40 questions, gold SQL, result-set comparison, grounding metrics, oracle self-check | 1:00 |
| 10 | Evaluation results | Accuracy overall and by category; grounding numbers; runs and range | 1:00 |
| 11 | What went wrong and the fixes | 2–3 failure examples with before/after accuracy | 1:00 |
| 12 | Dashboard | 2 screenshots: executive summary and a drill-through | 0:45 |
| 13 | Insights | 3 findings, each with one number and one recommendation | 1:30 |
| 14 | Limitations and next steps | | 0:30 |
| 15 | Thank you / questions | Repo link, demo link | — |

## Likely questions to prepare for
- *Why not just use a fixed dashboard?* Dashboards answer only the questions they were built for; the eval shows how reliably the assistant handles new ones.
- *How do you know the answers are right?* Gold SQL comparison, SQL shown to users, numeric grounding check.
- *What if the LLM writes a destructive query?* Three layers; show the guardrail tests.
- *Why your own agent loop rather than LangChain?* Transparency for evaluation; see `docs/04_assistant_design.md`.
- *Is 40 questions enough?* State the confidence interval and the blind-question mitigation.
- *Cost?* Report the tokens and dollars for one full evaluation run from your API dashboard.
