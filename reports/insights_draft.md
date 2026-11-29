# Insights draft

> **SYNTHETIC DATA.** These numbers come from the test fixtures, not from CMS. Rebuild with real data (`HPA_DATA_SOURCE=cms`) before using any finding.

Each section shows a candidate finding, the numbers behind it and a draft recommendation. Choose the 3 to 5 strongest for the final insights report, rewrite the recommendations in your own words, and state the measurement period and the caveats (suppressed values, unweighted averages, association is not causation).

## 1. Which conditions drive readmission penalties

**Question:** For each HRRP condition, what share of hospitals has more readmissions than expected?

| condition_name                               |   hospitals_reported |   pct_hospitals_with_excess |   avg_excess_readmission_ratio |
|:---------------------------------------------|---------------------:|----------------------------:|-------------------------------:|
| Heart failure                                |                  177 |                        63.8 |                         1.0214 |
| Coronary artery bypass graft (CABG) surgery  |                   78 |                        57.7 |                         0.998  |
| Heart attack (acute myocardial infarction)   |                  177 |                        54.8 |                         1.0023 |
| Elective hip/knee replacement                |                  177 |                        54.2 |                         1.0022 |
| Chronic obstructive pulmonary disease (COPD) |                  174 |                        47.7 |                         0.9963 |
| Pneumonia                                    |                  180 |                        45   |                         0.9945 |

**Draft recommendation:** Prioritise readmission-reduction work (discharge planning, follow-up calls, medication reconciliation) on Heart failure, where the largest share of hospitals exceeds expected readmissions.

<details><summary>SQL</summary>

```sql
SELECT condition_name, hospitals_reported, pct_hospitals_with_excess, avg_excess_readmission_ratio
FROM bi.v_condition_summary ORDER BY pct_hospitals_with_excess DESC
```

</details>

## 2. Overall star rating and readmissions

**Question:** Do higher-rated hospitals have lower excess readmission ratios?

|   overall_star_rating |   hospitals |   avg_err |   avg_conditions_in_excess |
|----------------------:|------------:|----------:|---------------------------:|
|                     1 |          17 |    1.0601 |                       4.92 |
|                     2 |          46 |    1.0293 |                       3.98 |
|                     3 |          70 |    1.0032 |                       2.8  |
|                     4 |          51 |    0.9798 |                       1.8  |
|                     5 |          17 |    0.945  |                       1.27 |

**Draft recommendation:** Use the overall star rating as a screening signal, but check condition-level ratios: even 5-star hospitals average 1.27 conditions in excess.

<details><summary>SQL</summary>

```sql
SELECT overall_star_rating, count(*) AS hospitals,
round(avg(avg_excess_readmission_ratio), 4) AS avg_err,
round(avg(readmission_conditions_excess), 2) AS avg_conditions_in_excess
FROM bi.v_hospital_scorecard WHERE overall_star_rating IS NOT NULL
GROUP BY 1 ORDER BY 1
```

</details>

## 3. Patient experience and readmissions

**Question:** Is the HCAHPS summary star rating associated with the excess readmission ratio?

|   correlation |   hospitals |
|--------------:|------------:|
|        -0.642 |         173 |

**Draft recommendation:** The correlation is -0.642. If it is clearly negative, patient-experience programmes (communication about medicines, discharge information) are a plausible lever for readmissions.

<details><summary>SQL</summary>

```sql
SELECT round(corr(hcahps_summary_star, avg_excess_readmission_ratio)::numeric, 3) AS correlation,
count(*) FILTER (WHERE hcahps_summary_star IS NOT NULL
AND avg_excess_readmission_ratio IS NOT NULL) AS hospitals
FROM bi.v_hospital_scorecard
```

</details>

## 4. Ownership, spending and outcomes

**Question:** How do spending, readmissions and mortality compare by ownership group?

| ownership_group                |   hospitals |   avg_mspb |   avg_err |   avg_mortality_measures_worse |
|:-------------------------------|------------:|-----------:|----------:|-------------------------------:|
| Government                     |          49 |      1.026 |    1.0081 |                           0.2  |
| For-profit                     |          40 |      1.02  |    0.9941 |                           0.15 |
| Non-profit                     |         134 |      1.014 |    1.0019 |                           0.08 |
| Veterans Health Administration |           7 |    nan     |  nan      |                           0.14 |

**Draft recommendation:** Government hospitals have the highest average Medicare spending per episode; review whether the extra spending buys better outcomes before treating it as a quality investment.

<details><summary>SQL</summary>

```sql
SELECT ownership_group, count(*) AS hospitals, round(avg(mspb_ratio), 3) AS avg_mspb,
round(avg(avg_excess_readmission_ratio), 4) AS avg_err,
round(avg(mortality_measures_worse), 2) AS avg_mortality_measures_worse
FROM bi.v_hospital_scorecard WHERE in_general_info
GROUP BY 1 HAVING count(*) >= 5 ORDER BY avg_mspb DESC NULLS LAST
```

</details>

## 5. State outliers

**Question:** Which states (with at least 10 hospitals reporting) have the highest and lowest average excess readmission ratio?

| state_code   | state_name    |   hospitals |   avg_excess_readmission_ratio |   pct_conditions_with_excess_readmissions |
|:-------------|:--------------|------------:|-------------------------------:|------------------------------------------:|
| MI           | Michigan      |          14 |                         1.0191 |                                      62.7 |
| MA           | Massachusetts |          12 |                         1.0174 |                                      72.4 |
| NY           | New York      |          30 |                         1.0134 |                                      64.7 |
| OH           | Ohio          |          18 |                         1.0078 |                                      43.8 |
| TX           | Texas         |          31 |                         1.0076 |                                      56.6 |
| GA           | Georgia       |          14 |                         1.0059 |                                      61.1 |
| IL           | Illinois      |          16 |                         1.003  |                                      50.7 |
| AZ           | Arizona       |          10 |                         0.9954 |                                      44.6 |
| FL           | Florida       |          25 |                         0.9952 |                                      49.6 |
| CA           | California    |          34 |                         0.9889 |                                      41.7 |
| PA           | Pennsylvania  |          20 |                         0.9886 |                                      50.5 |

**Draft recommendation:** State leaders in Michigan could benchmark against the lowest-ratio states and focus on post-discharge care coordination across hospitals.

<details><summary>SQL</summary>

```sql
SELECT state_code, state_name, hospitals, avg_excess_readmission_ratio,
pct_conditions_with_excess_readmissions
FROM bi.v_state_summary
WHERE avg_excess_readmission_ratio IS NOT NULL AND hospitals >= 10
ORDER BY avg_excess_readmission_ratio DESC
```

</details>

## 6. Spending versus quality

**Question:** Do hospitals in the highest MSPB quartile have worse readmission or mortality results?

|   mspb_quartile |   hospitals |   min_mspb |   max_mspb |   avg_err |   avg_mortality_measures_worse |
|----------------:|------------:|-----------:|-----------:|----------:|-------------------------------:|
|               1 |          46 |       0.84 |       0.98 |    0.9898 |                           0.13 |
|               2 |          46 |       0.98 |       1.01 |    0.9984 |                           0.09 |
|               3 |          46 |       1.02 |       1.06 |    1.0117 |                           0.13 |
|               4 |          45 |       1.06 |       1.16 |    1.0097 |                           0.18 |

**Draft recommendation:** Compare quartile 4 with quartile 1: if readmissions are no better at higher spending, post-acute spending (skilled nursing, home health) in the 30 days after discharge is the place to look.

<details><summary>SQL</summary>

```sql
WITH q AS (SELECT *, ntile(4) OVER (ORDER BY mspb_ratio) AS mspb_quartile
FROM bi.v_hospital_scorecard WHERE mspb_ratio IS NOT NULL)
SELECT mspb_quartile, count(*) AS hospitals, round(min(mspb_ratio), 2) AS min_mspb,
round(max(mspb_ratio), 2) AS max_mspb, round(avg(avg_excess_readmission_ratio), 4) AS avg_err,
round(avg(mortality_measures_worse), 2) AS avg_mortality_measures_worse
FROM q GROUP BY 1 ORDER BY 1
```

</details>
