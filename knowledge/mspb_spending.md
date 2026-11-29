---
title: Medicare Spending Per Beneficiary (MSPB)
source_url: https://data.cms.gov/provider-data/dataset/rrqw-56er
note: Project knowledge note summarizing CMS documentation. Verify against the source before citing in the final report.
---

## What MSPB measures
The Medicare Spending Per Beneficiary (MSPB) measure shows whether Medicare spends more, less, or about the same for an episode of care at a specific hospital compared with hospitals nationally. An MSPB episode covers Medicare Part A and Part B claims from 3 days before a hospital admission through 30 days after discharge, so it includes post-acute care such as skilled nursing and home health, not just the hospital stay.

## How the score is calculated
Spending is price-standardized (to remove regional differences in Medicare payment rates) and risk-adjusted (for patient age and severity of illness). The hospital's MSPB amount is then divided by the national median MSPB amount. The result is the MSPB ratio: 1.00 means spending equals the national median, a value below 1 means Medicare spends less per episode than at the median hospital, and a value above 1 means it spends more.

## Interpreting MSPB
A lower ratio means lower spending, which is efficient only if quality is not worse. Analyses should pair MSPB with outcome measures such as readmissions and mortality before calling a hospital efficient. MSPB is also used in the efficiency domain of the Hospital Value-Based Purchasing Program.

## In this warehouse
dw.fact_spending.mspb_ratio holds the score for measure MSPB-1. Hospitals not paid under the inpatient prospective payment system (for example Critical Access Hospitals) usually show "Not Available", which is stored as NULL.
