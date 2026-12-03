# Power BI dashboard build guide

Power BI Desktop runs on Windows, so the `.pbix` file is built by hand from this guide.
Allow about 3 to 4 hours. Save the result as `powerbi/hospital_performance.pbix` and commit it.

## 1. Connect to the warehouse

1. Install Power BI Desktop (free, Microsoft Store). Power BI includes a PostgreSQL connector;
   if it asks for the Npgsql provider, install the version it links to.
2. **Home > Get data > PostgreSQL database.** Server `localhost:5432`, database `hospital_dw`,
   **Import** mode (the data is small and Import makes filters fast).
3. Sign in with the read-only `hpa_reader` user (Database credentials).
4. In the Navigator select these tables from the `dw` schema:
   `dim_hospital`, `dim_state`, `dim_condition`, `dim_measure`, `dim_period`,
   `fact_readmission`, `fact_outcome`, `fact_patient_experience`, `fact_spending`.
5. Click **Transform data**, and rename each query to drop the `dw ` prefix (for example `dw dim_hospital` → `dim_hospital`).
   Check that `ccn` and `zip_code` are **Text**, not numbers, so leading zeros are kept. **Close & Apply.**

## 2. Model (Model view)

Power BI may auto-detect some relationships; delete any that differ from this list.
All are many-to-one, single direction, from the fact to the dimension.

| From (many) | To (one) |
|---|---|
| fact_readmission[hospital_key] | dim_hospital[hospital_key] |
| fact_outcome[hospital_key] | dim_hospital[hospital_key] |
| fact_patient_experience[hospital_key] | dim_hospital[hospital_key] |
| fact_spending[hospital_key] | dim_hospital[hospital_key] |
| dim_hospital[state_code] | dim_state[state_code] |
| fact_readmission[condition_code] | dim_condition[condition_code] |
| fact_outcome[condition_code] | dim_condition[condition_code] |
| fact_readmission[measure_id] | dim_measure[measure_id] |
| fact_outcome[measure_id] | dim_measure[measure_id] |
| fact_patient_experience[measure_id] | dim_measure[measure_id] |
| fact_spending[measure_id] | dim_measure[measure_id] |
| fact_* [period_key] | dim_period[period_key] |

Then:
- Set `dim_state[state_name]` **Data category = State or Province** (for the map).
- Set `dim_hospital[city]` **Data category = City**.
- Hide the key columns (`hospital_key`, `period_key`) in report view.
- Create an empty `_Measures` table (**Home > Enter data**) and add every measure from `measures.dax`.
  Format: ratios to 3 decimals; `%` measures as Percentage with 1 decimal.
- **View > Themes > Browse for themes** and load `theme.json`.

## 3. Pages

### Page 1 — Executive summary
- **Cards (top row):** Hospitals · Avg Excess Readmission Ratio · % Hospitals with Any Excess ·
  Avg Overall Star Rating · Avg HCAHPS Summary Star · Avg MSPB Ratio.
- **Filled map:** Location `dim_state[state_name]`, color by `Avg Excess Readmission Ratio`
  (Format > Fill colors > fx > Gradient, minimum blue, maximum red, center 1.0).
- **Clustered bar:** `dim_condition[condition_name]` by `% Conditions in Excess`, sorted descending.
- **Column chart:** `dim_hospital[overall_star_rating]` by `Avg Excess Readmission Ratio` (shows the quality gradient).
- **Slicers:** `dim_state[region]`, `dim_hospital[hospital_type]`, `dim_hospital[ownership_group]`.
- Text box: data source, measurement period (from `dim_period[label]`) and "Lower ratio = better".

### Page 2 — State drill-down
- Slicer: `dim_state[state_name]` (single select).
- Cards: Hospitals · Avg Excess Readmission Ratio · State Rank by ERR · ERR vs National · Avg MSPB Ratio.
- Matrix: rows `dim_condition[condition_name]`; values Avg Excess Readmission Ratio, Conditions in Excess,
  Conditions Reported, Total Discharges. Conditional formatting on the ratio with the `ERR Color` measure
  (Format > Cell elements > Background color > fx > Field value).
- Table: hospitals in the state with `hospital_name`, `city`, `overall_star_rating`, Avg Excess Readmission Ratio,
  Avg MSPB Ratio, HF 30-day Death Rate %, Safety Measures Worse, sorted by the ratio descending.
- Scatter: `dim_hospital[hospital_name]` as values, X = Avg MSPB Ratio, Y = Avg Excess Readmission Ratio,
  size = Total Discharges (spending versus readmissions).

### Page 3 — Hospital drill-through
- **Drill-through field:** `dim_hospital[hospital_name]` (Visualizations pane > Drill through). Users right-click a hospital anywhere and choose Drill through.
- Cards: overall star rating, HRRP Risk Flag, Worst Condition, Avg MSPB Ratio, Avg HCAHPS Summary Star, Avg PSI 90.
- Bar chart: condition by Avg Excess Readmission Ratio with a constant line at 1.0 (Analytics pane).
- Table from `fact_outcome` with `dim_measure[measure_name]`, `score`, `compared_to_national`, filtered to `measure_family` MORTALITY and PATIENT_SAFETY.
- Table from `fact_patient_experience` with `dim_measure[measure_name]` and `star_rating`.

### Page 4 — Condition drill-down
- Slicer: `dim_condition[condition_name]`.
- Cards: Conditions Reported (hospitals reporting), % Conditions in Excess, Avg Excess Readmission Ratio, Avg 30-day Death Rate %.
- Bar chart: top 15 states by Avg Excess Readmission Ratio for the condition (Top N filter).
- Column chart: `dim_hospital[ownership_group]` by Avg Excess Readmission Ratio.
- Table: the 20 hospitals with the highest ratio for the condition.

## 4. Check before submitting
Use this list to confirm the dashboard meets the success criteria in the proposal:
- [ ] Each business question in `docs/01_requirements.md` is answered on a named page (fill in the mapping table there).
- [ ] Card values match the warehouse. For example, `Avg Excess Readmission Ratio` filtered to Heart failure
      must equal `SELECT avg(excess_readmission_ratio) FROM dw.fact_readmission WHERE condition_code = 'HF'`.
- [ ] Slicer changes respond within a few seconds.
- [ ] A first-time user can find their state's worst-performing condition (Page 2, matrix sorted by ratio).
- [ ] Screenshots of each page saved to `docs/img/` for the final report.
