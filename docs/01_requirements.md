# Requirements document

**Project:** GenAI-Powered Hospital Performance Analytics · **Author:** Swayon Bhunia · **Version:** 1.0

## 1. Users

| User | Goal | What they need | Primary interface |
|---|---|---|---|
| Hospital administrator (CEO, COO, CFO) | Know where the hospital stands and where it risks Medicare penalties | Few headline KPIs, comparison with peers, plain-English answers | Dashboard summary; assistant |
| Quality director | Find the conditions and measures to improve first | Condition-level readmission, mortality and safety results, with definitions | Dashboard drill-downs; assistant |
| State or system policymaker | Compare hospitals and states | State rankings, distributions, ownership comparisons | Dashboard state page; assistant |
| Analyst (secondary) | Answer new questions quickly and check the numbers | The SQL behind every answer, and access to the warehouse | Assistant (SQL shown); warehouse |

**Assumptions.** Users cannot write SQL. They know the clinical terms (heart failure, readmission) but not CMS
methodology (excess readmission ratio, MSPB), which is why definitions must be cited.

## 2. Business questions

| ID | Question | Answered by |
|---|---|---|
| BQ1 | Which conditions put our hospital at risk of an HRRP payment reduction? | Hospital page; assistant |
| BQ2 | How do our readmission ratios compare with the state and the nation? | State and hospital pages (ERR vs National) |
| BQ3 | Which states and hospitals have the highest and lowest excess readmission ratios? | Summary map; state page |
| BQ4 | Which condition has the largest share of hospitals with excess readmissions? | Summary page; condition page |
| BQ5 | Are higher-rated hospitals (overall stars) better on readmissions and mortality? | Summary page; insights report |
| BQ6 | Is patient experience (HCAHPS) related to readmissions? | Insights report; assistant |
| BQ7 | Does higher Medicare spending per episode come with better outcomes? | State page scatter; insights report |
| BQ8 | How do for-profit, non-profit and government hospitals compare on cost and quality? | Summary slicers; condition page |
| BQ9 | Which hospitals have 30-day death rates worse than the national rate? | Hospital page; assistant |
| BQ10 | What is our state's worst-performing condition? | State page matrix; assistant |
| BQ11 | What does a measure mean and how does CMS calculate it? | Assistant (RAG with citations) |
| BQ12 | Which hospitals lack data, and why? | Assistant; data-quality report |

## 3. KPI definitions

| KPI | Definition | Source column | Better is | Notes |
|---|---|---|---|---|
| Excess readmission ratio (ERR) | Predicted ÷ expected 30-day readmission rate for a condition | `fact_readmission.excess_readmission_ratio` | Lower (< 1) | > 1 counts toward the HRRP penalty |
| % conditions in excess | Hospital-condition pairs with ERR > 1 ÷ pairs with an ERR | `fact_readmission.is_excess` | Lower | Excludes suppressed ratios |
| Hospitals with any excess | Hospitals with at least one condition with ERR > 1 | `fact_readmission` | Lower | Proxy for HRRP penalty exposure, not the actual penalty amount |
| Overall star rating | CMS Overall Hospital Quality Star Rating, 1 to 5 | `dim_hospital.overall_star_rating` | Higher | Not every hospital is rated |
| 30-day death rate | Risk-standardized mortality for AMI, HF, PN, COPD, CABG, stroke | `fact_outcome.score` (MORT_30_*) | Lower | Percent |
| Mortality measures worse | Mortality measures rated worse than national | `fact_outcome.compared_to_national` | Lower | Count per hospital |
| PSI 90 | CMS patient safety and adverse events composite | `fact_outcome.score` (PSI_90) | Lower | |
| HCAHPS summary star | HCAHPS summary star rating, 1 to 5 | `fact_patient_experience.star_rating` (H_STAR_RATING) | Higher | Needs ≥ 100 surveys |
| % definitely recommend | Patients who would definitely recommend the hospital | `fact_patient_experience.answer_percent` (H_RECMND_DY) | Higher | |
| MSPB ratio | Hospital MSPB episode spending ÷ national median | `fact_spending.mspb_ratio` | Lower (< 1), if quality holds | Episode: 3 days before to 30 days after |

Averages across hospitals are simple (unweighted) means unless stated otherwise.

## 4. Functional requirements

| ID | Requirement |
|---|---|
| FR1 | Load the five CMS datasets from the CMS Provider Data Catalog by dataset ID, and record row counts and file hashes |
| FR2 | Model the data as a star schema joined on CCN, keeping hospitals missing from General Information |
| FR3 | Run automated data-quality checks after every load, and stop on errors |
| FR4 | The assistant answers plain-English questions by writing and running SQL, and shows the SQL, the data and a chart |
| FR5 | The assistant cites CMS documentation for every definition or methodology statement |
| FR6 | The assistant has read-only access and cannot change data |
| FR7 | An evaluation harness scores the assistant on 40 questions with known answers |
| FR8 | The dashboard has an executive summary and drill-downs by state, hospital and condition |

## 5. Non-functional requirements
- **Accuracy:** target agreed with the advisor (suggested: ≥ 80% on data questions, 100% of definitions cited).
- **Safety:** three guardrail layers (SQL parser, read-only role, read-only transaction with a 15 s timeout).
- **Performance:** assistant answers in under 30 s median; dashboard filters respond in a few seconds.
- **Reproducibility:** one command rebuilds the warehouse; all code and the test set are in Git.
- **Privacy:** only public, hospital-level data; no patient-level data, so no IRB review is expected.

## 6. Out of scope
Patient-level data, predicting future penalties or exact payment amounts, real-time data, and hospitals outside
the CMS Hospitals topic (for example nursing homes).

## 7. Dashboard traceability (fill in after building)

| BQ | Page | Visual | Verified on (date) |
|---|---|---|---|
| BQ1 | Hospital drill-through | HRRP Risk Flag card, condition bar chart | |
| BQ2 | State / Hospital | ERR vs National card | |
| BQ3 | Executive summary | Filled map | |
| BQ4 | Executive summary | Condition bar chart | |
| BQ5 | Executive summary | Star rating column chart | |
| BQ7 | State | MSPB vs ERR scatter | |
| BQ8 | Executive summary | Ownership slicer | |
| BQ9 | Hospital drill-through | Outcomes table | |
| BQ10 | State | Condition matrix | |
