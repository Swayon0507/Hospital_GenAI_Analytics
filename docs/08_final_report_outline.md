# Final report outline

Target length: 20–30 pages plus appendices (confirm the required format with the advisor).
Each section lists where its content already lives in this repository.

| # | Section | Content | Source in repo | Pages |
|---|---|---|---|---|
| | Abstract | Problem, approach, accuracy result, key finding (≤ 250 words) | — | 0.5 |
| 1 | Introduction | HRRP penalties, fragmented CMS data, why GenAI on a tested model | Proposal | 2 |
| 2 | Related work | Text-to-SQL benchmarks (e.g. Spider, BIRD), RAG, LLM evaluation, prior CMS analyses. Cite papers you have read. | — | 2–3 |
| 3 | Requirements | Users, business questions, KPIs | `docs/01_requirements.md` | 2 |
| 4 | Data and model | Sources, cleaning rules, star schema, design decisions | `docs/02_data_model.md` | 3 |
| 5 | Data quality | Checks, tests of the tests, results on real data | `docs/03_data_quality_test_plan.md`, `reports/dq_report.md` | 2 |
| 6 | Assistant design | Architecture, guardrails, prompt rules, retrieval | `docs/04_assistant_design.md` | 3 |
| 7 | Evaluation | Method, results tables, failure analysis, before/after fixes, threats to validity | `docs/05_evaluation_plan.md`, `eval/results/*/report.md` | 4 |
| 8 | Dashboard | Pages with screenshots, traceability to business questions | `powerbi/BUILD_GUIDE.md`, `docs/01_requirements.md` §7 | 2 |
| 9 | Insights and recommendations | 3–5 findings, each with its number, chart, caveat and recommendation | `reports/insights_draft.md` | 3 |
| 10 | Limitations and future work | One release, no trends, unweighted averages, small eval set; add trends, Census data, more providers | — | 1 |
| 11 | Conclusion | | — | 0.5 |
| | References | CMS sources, papers, tools | — | |
| A | Appendix: full test set and per-question results | | `eval/questions.yaml`, `results.csv` | |
| B | Appendix: data-quality results | | `reports/dq_report.md` | |
| C | Appendix: user guide | | `docs/06_user_guide.md` | |

## Writing checklist
- [ ] Every number in the report comes from real CMS data (not the synthetic fixtures). Search the report for the fixture banner text.
- [ ] Each finding states the measurement period and that it shows association, not causation.
- [ ] Accuracy is reported with the number of runs and the range, and with the 40-question confidence caveat.
- [ ] The knowledge notes are checked against the CMS pages they summarize, and the report cites the CMS pages directly.
- [ ] Figures: architecture diagram, ERD, accuracy-by-category chart, 2–3 dashboard screenshots, 1 chart per finding.
