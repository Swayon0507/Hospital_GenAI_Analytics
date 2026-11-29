---
title: Hospital Readmissions Reduction Program (HRRP)
source_url: https://www.cms.gov/medicare/quality/value-based-programs/hospital-readmissions
also_see: https://www.cms.gov/medicare/payment/prospective-payment-systems/acute-inpatient-pps/hospital-readmissions-reduction-program-hrrp
note: Project knowledge note summarizing CMS documentation. Verify against the source before citing in the final report.
---

## What HRRP is
HRRP is a Medicare value-based purchasing program that lowers inpatient payments to hospitals whose 30-day readmission performance is worse than expected. CMS began the payment reductions in October 2012 (federal fiscal year 2013). It applies to subsection (d) hospitals paid under the Inpatient Prospective Payment System (IPPS). Critical Access Hospitals are not part of it, and Maryland hospitals are exempt from the payment reductions under Maryland's separate agreement with CMS.

## Conditions and procedures covered
HRRP measures 30-day risk-standardized unplanned readmissions for six conditions or procedures: acute myocardial infarction (heart attack, AMI), heart failure (HF), pneumonia (PN), chronic obstructive pulmonary disease (COPD), elective primary total hip and/or total knee arthroplasty (THA/TKA, hip/knee replacement), and coronary artery bypass graft surgery (CABG). A readmission counts if it is unplanned and happens within 30 days of discharge from the initial (index) admission, at any acute care hospital.

## Excess readmission ratio (ERR)
The excess readmission ratio is the hospital's predicted readmission rate divided by its expected readmission rate for a condition. Predicted reflects this hospital's own performance with its case mix; expected is what an average hospital would achieve with the same patients. Both are risk-adjusted. An ERR above 1.0 means the hospital had more readmissions than expected for its patients (excess readmissions); an ERR below 1.0 means fewer than expected. Only conditions with an ERR above 1.0 contribute to the payment reduction.

## Payment reduction
CMS converts the excess readmissions across the six measures into a payment adjustment factor. The reduction is capped at 3 percent of the hospital's base operating DRG payments. Since FY 2019 hospitals are compared with peer hospitals that treat a similar share of patients dually eligible for Medicare and Medicaid (peer groups by quintile), so safety-net hospitals are not compared directly with hospitals serving few low-income patients.

## Minimum volume and suppressed values
A measure is only used in the payment calculation when the hospital has at least 25 eligible discharges for it. In the public file, CMS reports "N/A" or "Too Few to Report" instead of numbers when a hospital has too few cases or the result would identify patients. These are missing values, not zeros, and should be excluded from averages.

## Performance period
Each HRRP fiscal year uses a multi-year performance period of discharges. The FY 2026 program uses discharges from July 1, 2021 to June 30, 2024. The Start Date and End Date columns in the file give the period for each row.

## How to read the public file
Each row is one hospital and one measure, named like READM-30-HF-HRRP. Columns include Number of Discharges, Excess Readmission Ratio, Predicted Readmission Rate, Expected Readmission Rate, Number of Readmissions and a Footnote. In this warehouse it is stored in dw.fact_readmission; is_excess is true when the ERR is above 1.
