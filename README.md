# GenAI-Powered Hospital Performance Analytics

Ask questions about US hospital performance in plain English and get answers backed by CMS data and cited sources.

Graduate project · Swayon Bhunia · M.S. Computer Science (AI Track), Binghamton University

The system combines:
- **A tested PostgreSQL star schema** built from five public CMS datasets
- **A GenAI assistant**: a text-to-SQL agent with retrieval-augmented generation (RAG) over CMS documentation, in a Streamlit chat app
- **A formal evaluation** on 40 questions with known answers, scoring accuracy and grounding
- **A Power BI dashboard**: an executive summary plus drill-downs by state, hospital and condition

## Architecture

```mermaid
flowchart LR
    subgraph CMS[CMS Provider Data Catalog]
        A1[General Information]
        A2[HRRP FY 2026]
        A3[Complications and Deaths]
        A4[HCAHPS]
        A5[MSPB]
    end
    CMS -->|hpa.download| R[raw CSVs]
    R -->|hpa.load_staging| S[(staging<br/>all TEXT)]
    S -->|sql/10, sql/20| W[(dw<br/>star schema)]
    W -->|sql/30| B[(bi<br/>views)]
    W --> Q{53 data-quality<br/>checks}
    B --> AS[GenAI assistant<br/>text-to-SQL + RAG]
    D[CMS docs] --> AS
    W --> PBI[Power BI dashboard]
    AS --> E[Evaluation harness<br/>40 questions]
```

## Quick start

Requirements: Python 3.10+, PostgreSQL 14+ and an Anthropic or OpenAI API key.

```bash
git clone <your-repo-url> && cd hospital-genai-analytics
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # then edit DATABASE_URL and your API key
createdb hospital_dw

export PYTHONPATH=src                                  # Windows PowerShell: $env:PYTHONPATH="src"
python -m hpa.pipeline all --download                  # download CMS data, build the warehouse, run checks
python -m hpa.pipeline reader --password "<pick one>"  # create the read-only assistant user
# set ASSISTANT_DATABASE_URL in .env to that user, then:
streamlit run app/streamlit_app.py
```

### Try it without downloading CMS data
`HPA_DATA_SOURCE=fixtures` builds the warehouse from **synthetic** CSVs in `data/fixtures/`. They copy the real CMS
column layouts and messy values, but every hospital and number is invented. Use them for development and tests only.

```bash
python scripts/make_fixtures.py
HPA_DATA_SOURCE=fixtures python -m hpa.pipeline all
```

## Common commands

| Task | Command |
|---|---|
| Download CMS data and docs | `python -m hpa.download` |
| Build warehouse + run checks | `python -m hpa.pipeline all` |
| Run data-quality checks only | `python -m hpa.pipeline dq` → `reports/dq_report.md` |
| Run the assistant | `streamlit run app/streamlit_app.py` |
| Evaluate the assistant | `python -m hpa.eval.harness` → `eval/results/<run>/report.md` |
| Check the harness itself | `python -m hpa.eval.harness --provider oracle` (must score 40/40) |
| Draft the insights | `python -m hpa.insights` → `reports/insights_draft.md` |
| Run all tests | `pytest` (needs a local Postgres; uses a separate `hospital_dw_test` database) |

`make help` lists the same commands as Makefile targets.

## Repository layout

```
config/datasets.yaml        CMS dataset IDs and reference documents
sql/                        01 schemas + parsers · 10 dimensions · 20 facts · 30 BI views · 40 read-only role
src/hpa/
  download.py               resolves CMS dataset IDs to current CSVs and downloads them
  load_staging.py           CSV -> staging (TEXT), with row counts and hashes in audit.load_log
  pipeline.py               orchestrates stage -> build -> dq
  dq/checks.py              53 data-quality checks -> audit.dq_results + reports/dq_report.md
  assistant/                agent loop, LLM providers, SQL guardrail, schema context, RAG
  eval/harness.py           40-question evaluation, accuracy and grounding metrics
  insights.py               computes candidate findings for the insights report
app/streamlit_app.py        chat interface
eval/questions.yaml         the 40-question test set with gold SQL
knowledge/                  notes summarizing CMS documentation (RAG corpus; each cites its CMS page)
powerbi/                    DAX measures, theme and step-by-step build guide
docs/                       requirements, data model, DQ test plan, assistant design, evaluation plan,
                            user guide, demo script, report and presentation outlines, deployment
tests/                      46 tests: data quality, SQL guardrail, agent behaviour, evaluation harness, LLM adapters, app
scripts/make_fixtures.py    synthetic CMS-format test data
```

## Deliverables

| # | Deliverable | Where |
|---|---|---|
| 1 | Requirements document | `docs/01_requirements.md` |
| 2 | GitHub repository | this repository |
| 3 | Data-quality test plan and results | `docs/03_data_quality_test_plan.md`, `reports/dq_report.md` |
| 4 | GenAI assistant (deployed) | `app/`, `src/hpa/assistant/`, deployment in `docs/10_deployment.md` |
| 5 | Assistant evaluation report | `docs/05_evaluation_plan.md`, `eval/results/<run>/report.md` |
| 6 | Power BI dashboard | `powerbi/BUILD_GUIDE.md` → `powerbi/hospital_performance.pbix` |
| 7 | Insights report | `reports/insights_draft.md` → final write-up |
| 8 | User guide and demo video | `docs/06_user_guide.md`, `docs/07_demo_video_script.md` |
| 9 | Final report and presentation | `docs/08_final_report_outline.md`, `docs/09_presentation_outline.md` |

## Status and remaining work

Built and tested on synthetic fixtures (46 tests pass; the harness scores the oracle 40/40).
These steps need your machine, your API key or your own judgement:

- [ ] Download real CMS data and rebuild: `python -m hpa.pipeline all --download`. Explain every
      data-quality warning in `docs/03_data_quality_test_plan.md`, and fill in the row counts in `docs/02_data_model.md`.
- [ ] Check the gold SQL answers on real data, and spot-check a few against Care Compare.
- [ ] Read the `knowledge/` notes against the CMS pages they cite, and correct anything that differs.
- [ ] Run the evaluation with a real LLM 3 times; analyse failures, make fixes and report before/after (`docs/05_evaluation_plan.md`).
- [ ] Build the Power BI file from `powerbi/BUILD_GUIDE.md` and save screenshots.
- [ ] Choose 3 to 5 findings from `reports/insights_draft.md` (real data) and write the recommendations in your own words.
- [ ] Deploy (`docs/10_deployment.md`), record the demo (`docs/07_demo_video_script.md`), and write the report and slides.

## Data
All data is public, hospital-level CMS data from the
[Provider Data Catalog](https://data.cms.gov/provider-data/topics/hospitals). No patient-level data is used.
Field definitions: the [CMS Hospital Data Dictionary](https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/hospital/HOSPITAL_Data_Dictionary.pdf).
