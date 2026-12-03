"""Compute the candidate findings for the insights report.

    python -m hpa.insights          # writes reports/insights_draft.md

Every finding is computed from the warehouse, and the SQL is printed beside it
so each number can be reproduced. The recommendations are drafts: edit them
after you have read the real numbers. Associations here are not causal.
"""
from __future__ import annotations

import sys

import pandas as pd

from . import config, db

FINDINGS = [
    {
        "title": "Which conditions drive readmission penalties",
        "question": "For each HRRP condition, what share of hospitals has more readmissions than expected?",
        "sql": """SELECT condition_name, hospitals_reported, pct_hospitals_with_excess, avg_excess_readmission_ratio
                  FROM bi.v_condition_summary ORDER BY pct_hospitals_with_excess DESC""",
        "draft": "Prioritise readmission-reduction work (discharge planning, follow-up calls, medication "
                 "reconciliation) on {top}, where the largest share of hospitals exceeds expected readmissions.",
        "top": lambda df: df.iloc[0]["condition_name"],
    },
    {
        "title": "Overall star rating and readmissions",
        "question": "Do higher-rated hospitals have lower excess readmission ratios?",
        "sql": """SELECT overall_star_rating, count(*) AS hospitals,
                         round(avg(avg_excess_readmission_ratio), 4) AS avg_err,
                         round(avg(readmission_conditions_excess), 2) AS avg_conditions_in_excess
                  FROM bi.v_hospital_scorecard WHERE overall_star_rating IS NOT NULL
                  GROUP BY 1 ORDER BY 1""",
        "draft": "Use the overall star rating as a screening signal, but check condition-level ratios: "
                 "even 5-star hospitals average {top} conditions in excess.",
        "top": lambda df: df.iloc[-1]["avg_conditions_in_excess"],
    },
    {
        "title": "Patient experience and readmissions",
        "question": "Is the HCAHPS summary star rating associated with the excess readmission ratio?",
        "sql": """SELECT round(corr(hcahps_summary_star, avg_excess_readmission_ratio)::numeric, 3) AS correlation,
                         count(*) FILTER (WHERE hcahps_summary_star IS NOT NULL
                                          AND avg_excess_readmission_ratio IS NOT NULL) AS hospitals
                  FROM bi.v_hospital_scorecard""",
        "draft": "The correlation is {top}. If it is clearly negative, patient-experience programmes "
                 "(communication about medicines, discharge information) are a plausible lever for readmissions.",
        "top": lambda df: df.iloc[0]["correlation"],
    },
    {
        "title": "Ownership, spending and outcomes",
        "question": "How do spending, readmissions and mortality compare by ownership group?",
        "sql": """SELECT ownership_group, count(*) AS hospitals, round(avg(mspb_ratio), 3) AS avg_mspb,
                         round(avg(avg_excess_readmission_ratio), 4) AS avg_err,
                         round(avg(hf_death_rate), 2) AS avg_hf_death_rate_pct,
                         round(avg(safety_measures_worse), 2) AS avg_safety_measures_worse
                  FROM bi.v_hospital_scorecard WHERE in_general_info
                  GROUP BY 1 HAVING count(*) >= 5 ORDER BY avg_mspb DESC NULLS LAST""",
        "draft": "{top} hospitals have the highest average Medicare spending per episode; review whether the "
                 "extra spending buys better outcomes before treating it as a quality investment.",
        "top": lambda df: df.iloc[0]["ownership_group"],
    },
    {
        "title": "State outliers",
        "question": "Which states (with at least 10 hospitals reporting) have the highest and lowest average excess readmission ratio?",
        "sql": """SELECT state_code, state_name, hospitals, avg_excess_readmission_ratio,
                         pct_conditions_with_excess_readmissions
                  FROM bi.v_state_summary
                  WHERE avg_excess_readmission_ratio IS NOT NULL AND hospitals >= 10
                  ORDER BY avg_excess_readmission_ratio DESC""",
        "draft": "State leaders in {top} could benchmark against the lowest-ratio states and focus on "
                 "post-discharge care coordination across hospitals.",
        "top": lambda df: df.iloc[0]["state_name"],
    },
    {
        "title": "Spending versus quality",
        "question": "Do hospitals in the highest MSPB quartile have worse readmission, death-rate or safety results?",
        "sql": """WITH q AS (SELECT *, ntile(4) OVER (ORDER BY mspb_ratio) AS mspb_quartile
                             FROM bi.v_hospital_scorecard WHERE mspb_ratio IS NOT NULL)
                  SELECT mspb_quartile, count(*) AS hospitals, round(min(mspb_ratio), 2) AS min_mspb,
                         round(max(mspb_ratio), 2) AS max_mspb, round(avg(avg_excess_readmission_ratio), 4) AS avg_err,
                         round(avg(hf_death_rate), 2) AS avg_hf_death_rate_pct,
                         round(avg(safety_measures_worse), 2) AS avg_safety_measures_worse
                  FROM q GROUP BY 1 ORDER BY 1""",
        "draft": "Compare quartile 4 with quartile 1: if readmissions are no better at higher spending, "
                 "post-acute spending (skilled nursing, home health) in the 30 days after discharge is the place to look.",
        "top": lambda df: "",
    },
]


def main() -> int:
    eng = db.engine()
    src = db.scalar(eng, "SELECT max(data_source) FROM audit.load_log")
    lines = ["# Insights draft", ""]
    if src == "fixtures":
        lines += ["> **SYNTHETIC DATA.** These numbers come from the test fixtures, not from CMS. "
                  "Rebuild with real data (`HPA_DATA_SOURCE=cms`) before using any finding.", ""]
    lines += ["Each section shows a candidate finding, the numbers behind it and a draft recommendation. "
              "Choose the 3 to 5 strongest for the final insights report, rewrite the recommendations in your "
              "own words, and state the measurement period and the caveats (suppressed values, unweighted "
              "averages, association is not causation).", ""]
    for i, f in enumerate(FINDINGS, 1):
        df = db.query_df(eng, f["sql"])
        try:
            draft = f["draft"].format(top=f["top"](df))
        except Exception:
            draft = f["draft"]
        lines += [f"## {i}. {f['title']}", "", f"**Question:** {f['question']}", "",
                  df.to_markdown(index=False) if hasattr(df, "to_markdown") else df.to_string(index=False), "",
                  f"**Draft recommendation:** {draft}", "",
                  "<details><summary>SQL</summary>", "", "```sql",
                  "\n".join(line.strip() for line in f["sql"].strip().splitlines()), "```", "", "</details>", ""]
    config.REPORTS_DIR.mkdir(exist_ok=True)
    path = config.REPORTS_DIR / "insights_draft.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
