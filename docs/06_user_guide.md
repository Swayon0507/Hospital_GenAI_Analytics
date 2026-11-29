# User guide

For hospital administrators, quality staff and policymakers. No SQL needed.

## What you can ask
The assistant knows the latest public CMS data for US hospitals:
- **Readmissions** for heart attack, heart failure, pneumonia, COPD, hip/knee replacement and CABG surgery
- **30-day death rates**, patient safety indicators (including PSI 90) and hip/knee complications
- **Patient experience** (HCAHPS star ratings and survey results)
- **Medicare spending per episode** (MSPB)
- **Hospital details:** type, ownership, state and overall star rating

### Good questions
- "Which 5 states have the highest heart-failure excess readmission ratio?"
- "How many hospitals in Ohio have excess readmissions for pneumonia?"
- "Compare average Medicare spending for for-profit and non-profit hospitals."
- "What does an excess readmission ratio above 1 mean?"
- "In Texas, which hospitals have a heart failure death rate worse than the national rate?"
- "What is my state's worst-performing readmission condition?" (name the state)

### Tips
- Name the state, condition or measure. "Heart failure in Georgia" works better than "our numbers".
- Say how many results you want ("top 10").
- Ask follow-ups in the same conversation ("now only for non-profit hospitals").

## Reading an answer
1. **The answer** comes first, with the key figures.
2. **Chart and data:** open *Data* to see every row behind the answer.
3. **SQL used:** open it to see exactly how the number was calculated, or share it with an analyst to check.
4. **Sources:** definitions are cited as [S1], [S2]. Open *Sources* to see which CMS document each came from.

### How to read the measures
| Measure | Good direction |
|---|---|
| Excess readmission ratio | Below 1.0 (above 1.0 means more readmissions than expected, which counts toward the HRRP penalty) |
| Death rates, PSI scores, complications | Lower |
| HCAHPS stars, overall stars, % recommend | Higher |
| MSPB ratio | Below 1.0 means lower spending than the national median; check that quality holds |

## Limits
- Data covers one CMS release; there are no trends over time.
- Small hospitals often have no value for a measure (CMS suppresses small numbers). The assistant says when data is missing.
- State averages are simple averages across hospitals, not official CMS state rates.
- The assistant can read the data but cannot change it.
- If an answer looks wrong, check *SQL used* and rephrase the question more specifically.

## Dashboard
Open `powerbi/hospital_performance.pbix` in Power BI Desktop (or the published link).
- **Executive summary:** national KPIs, the readmission map and conditions ranked by excess readmissions. Use the
  region, hospital type and ownership slicers.
- **State:** pick a state to see its rank, its conditions and its hospitals.
- **Hospital:** right-click any hospital name and choose **Drill through > Hospital** for its full scorecard.
- **Condition:** pick a condition to see the states and hospitals with the highest ratios.

**Find your state's worst-performing condition in 3 steps:** open the State page → pick your state → sort the
condition matrix by *Avg Excess Readmission Ratio*. The top row is the worst condition.

## Running it yourself
See the README for setup. In short:
```bash
python -m hpa.pipeline all --download     # download CMS data and build the warehouse
streamlit run app/streamlit_app.py        # open the assistant
```
