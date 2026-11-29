---
title: Complications and Deaths measures
source_url: https://data.cms.gov/provider-data/dataset/ynj2-r877
also_see: https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/hospital/HOSPITAL_Data_Dictionary.pdf
note: Project knowledge note summarizing CMS documentation. Verify against the source before citing in the final report.
---

## What the dataset contains
The Complications and Deaths - Hospital dataset gives provider-level results for three groups of measures: 30-day death (mortality) rates, the CMS Patient Safety Indicators (PSIs), and the complication rate after elective hip or knee replacement. For every measure, lower values are better.

## 30-day mortality measures
The MORT_30 measures are 30-day risk-standardized death rates: the share of patients who died from any cause within 30 days of admission, adjusted for how sick the patients were. The dataset covers heart attack (MORT_30_AMI), heart failure (MORT_30_HF), pneumonia (MORT_30_PN), COPD (MORT_30_COPD), CABG surgery (MORT_30_CABG) and stroke (MORT_30_STK). Scores are percentages.

## Hip and knee complication rate
COMP_HIP_KNEE is the risk-standardized rate of serious complications after elective primary total hip or total knee replacement, such as heart attack, pneumonia, sepsis, surgical site bleeding, pulmonary embolism, joint or wound infection, mechanical complications, or death, within a set window after the procedure. Scores are percentages.

## Patient Safety Indicators (PSIs)
The PSIs, developed by the Agency for Healthcare Research and Quality (AHRQ), flag potentially avoidable safety events during a hospital stay. Individual indicators include PSI_03 pressure ulcer, PSI_04 death among surgical inpatients with serious treatable complications, PSI_06 iatrogenic pneumothorax, PSI_08 in-hospital fall with hip fracture, PSI_09 postoperative hemorrhage or hematoma, PSI_10 postoperative acute kidney injury requiring dialysis, PSI_11 postoperative respiratory failure, PSI_12 perioperative pulmonary embolism or deep vein thrombosis, PSI_13 postoperative sepsis, PSI_14 postoperative wound dehiscence, and PSI_15 abdominopelvic accidental puncture or laceration. Individual PSI scores are rates per 1,000 eligible discharges (PSI_04 per 1,000 surgical discharges with complications).

## PSI 90 composite
PSI_90 is the CMS Medicare PSI 90 patient safety and adverse events composite. It combines several individual PSIs into one weighted score so hospitals can be compared on overall safety. It is a ratio-style score where lower is better.

## Compared to National
Each row says whether the hospital's result is Better Than, No Different Than, or Worse Than the national rate (or value), based on whether the interval estimate (Lower Estimate to Higher Estimate) lies entirely below, overlaps, or lies entirely above the national figure. "Number of Cases Too Small" or "Not Available" means CMS does not report a comparison. In this warehouse the categories are shortened to Better, No Different, Worse, Too Few Cases and Not Available in dw.fact_outcome.compared_to_national.
