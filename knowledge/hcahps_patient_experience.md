---
title: HCAHPS patient experience survey
source_url: https://data.cms.gov/provider-data/dataset/dgck-syfz
also_see: https://hcahpsonline.org
note: Project knowledge note summarizing CMS documentation. Verify against the source before citing in the final report.
---

## What HCAHPS is
HCAHPS (Hospital Consumer Assessment of Healthcare Providers and Systems, pronounced "H-caps") is a national, standardized survey of adult patients about their recent inpatient stay. It has been used since 2006 so that patient-experience results can be compared fairly across hospitals. Results are adjusted for patient mix and survey mode.

## What it measures
The survey covers communication with nurses, communication with doctors, responsiveness of hospital staff, communication about medicines, discharge information, care transitions, cleanliness and quietness of the hospital environment, the patient's overall rating of the hospital (0 to 10), and whether the patient would recommend the hospital. CMS has revised the survey over time, so the exact set of measure IDs can change between releases.

## Star ratings
CMS converts HCAHPS results into star ratings from 1 (lowest) to 5 (highest) for each topic, and an HCAHPS Summary Star Rating (measure ID H_STAR_RATING) that combines them. A hospital needs at least 100 completed surveys over the reporting period to receive star ratings; otherwise the rating is "Not Available". Star rows have measure IDs ending in _STAR_RATING.

## Percent and linear mean rows
Besides star ratings, the file reports the percent of patients choosing each answer (for example H_HSP_RATING_9_10, the share who rated the hospital 9 or 10, and H_RECMND_DY, the share who would definitely recommend it), and linear mean scores on a 0-100 scale. Each row fills only the column that applies; the others say "Not Applicable".

## In this warehouse
dw.fact_patient_experience has one row per hospital and HCAHPS measure. Star rows fill star_rating and percent rows fill answer_percent. Number of completed surveys and the survey response rate are included so small samples can be identified. Higher is better for every HCAHPS measure.
