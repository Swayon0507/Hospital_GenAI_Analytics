# Data model

## Sources

| Dataset (CMS Provider Data Catalog ID) | Grain | Becomes |
|---|---|---|
| Hospital General Information (`xubh-q36u`) | hospital | `dw.dim_hospital` |
| Hospital Readmissions Reduction Program FY 2026 (`9n3s-kdb3`) | hospital × condition | `dw.fact_readmission` |
| Complications and Deaths - Hospital (`ynj2-r877`) | hospital × measure | `dw.fact_outcome` |
| Patient survey (HCAHPS) - Hospital (`dgck-syfz`) | hospital × HCAHPS measure | `dw.fact_patient_experience` |
| Medicare Spending Per Beneficiary - Hospital (`rrqw-56er`) | hospital × measure | `dw.fact_spending` |

All files join on the CMS Certification Number (CCN, the `Facility ID` column).

## Layers

| Schema | Contents | Written by |
|---|---|---|
| `staging` | The CSVs exactly as published, every column TEXT | `hpa.load_staging` |
| `dw` | Cleaned star schema | `sql/10_dimensions.sql`, `sql/20_facts.sql` |
| `bi` | Flattened views for Power BI and the assistant | `sql/30_views.sql` |
| `audit` | Load log (row counts, SHA-256 hashes) and data-quality results | loader, `hpa.dq.checks` |

## Star schema

```mermaid
erDiagram
    dim_state ||--o{ dim_hospital : "state_code"
    dim_hospital ||--o{ fact_readmission : "hospital_key"
    dim_hospital ||--o{ fact_outcome : "hospital_key"
    dim_hospital ||--o{ fact_patient_experience : "hospital_key"
    dim_hospital ||--o{ fact_spending : "hospital_key"
    dim_condition ||--o{ fact_readmission : "condition_code"
    dim_condition ||--o{ fact_outcome : "condition_code"
    dim_measure ||--o{ fact_readmission : "measure_id"
    dim_measure ||--o{ fact_outcome : "measure_id"
    dim_measure ||--o{ fact_patient_experience : "measure_id"
    dim_measure ||--o{ fact_spending : "measure_id"
    dim_period ||--o{ fact_readmission : "period_key"
    dim_period ||--o{ fact_outcome : "period_key"
    dim_period ||--o{ fact_patient_experience : "period_key"
    dim_period ||--o{ fact_spending : "period_key"

    dim_hospital {
        int hospital_key PK
        text ccn UK
        text hospital_name
        char state_code FK
        text hospital_type
        text ownership_group
        smallint overall_star_rating
        bool in_general_info
    }
    dim_state { char state_code PK
        text state_name
        text region }
    dim_condition { text condition_code PK
        text condition_name
        bool in_hrrp }
    dim_measure { text measure_id PK
        text measure_family
        text condition_code FK
        bool higher_is_better }
    dim_period { int period_key PK
        date start_date
        date end_date }
    fact_readmission { int hospital_key FK
        text measure_id FK
        numeric excess_readmission_ratio
        numeric predicted_readmission_rate
        numeric expected_readmission_rate
        bool is_excess }
    fact_outcome { int hospital_key FK
        text measure_id FK
        numeric score
        text compared_to_national }
    fact_patient_experience { int hospital_key FK
        text measure_id FK
        smallint star_rating
        numeric answer_percent }
    fact_spending { int hospital_key FK
        text measure_id FK
        numeric mspb_ratio }
```

## Design decisions
1. **Four fact tables, not one.** The sources measure different things at different grains, with different columns
   (a readmission ratio has predicted and expected rates; HCAHPS has stars and percents). One wide
   "measure value" table would force every column to be generic and make SQL harder for the LLM to write correctly.
2. **Surrogate `hospital_key`, natural `ccn` kept.** Integer keys make joins cheap; CCN stays for lookups and
   for matching new CMS releases.
3. **`dim_measure` describes every measure,** including its family and whether higher is better, so the
   assistant and the dashboard interpret direction correctly.
4. **Orphan hospitals are kept, not dropped.** A hospital that appears in HRRP but not in General Information
   keeps its readmission data; it is flagged `in_general_info = false`.
5. **Suppressed values are NULL, never 0,** so averages are not dragged down.
6. **The `bi` views are the LLM's first choice.** They remove most joins, which is the main source of
   text-to-SQL errors. Comments on every table and column are read into the LLM prompt.
7. **Rebuilt from scratch on each run.** The data is small (tens of thousands of rows), so a full rebuild is
   simpler and safer than incremental loads.

## Row counts (fill in after loading real data)
Run `python -m hpa.pipeline build` and copy the row counts it prints:

| Table | Rows |
|---|---|
| dim_hospital | |
| dim_measure | |
| fact_readmission | |
| fact_outcome | |
| fact_patient_experience | |
| fact_spending | |
