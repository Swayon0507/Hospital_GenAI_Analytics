---
title: Overall star rating, hospital information and CMS data conventions
source_url: https://data.cms.gov/provider-data/dataset/xubh-q36u
also_see: https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/hospital/HOSPITAL_Data_Dictionary.pdf
note: Project knowledge note summarizing CMS documentation. Verify against the source before citing in the final report.
---

## Hospital General Information
The Hospital General Information dataset lists every hospital registered with Medicare, with its address, phone number, hospital type (for example Acute Care Hospitals or Critical Access Hospitals), ownership, whether it provides emergency services, and its overall hospital star rating. It also gives, for each measure group, how many of the hospital's measures are better, no different or worse than national. It is the source of dw.dim_hospital.

## Overall Hospital Quality Star Rating
The overall star rating summarizes a hospital's quality on a scale of 1 to 5 stars, with 5 the best. It combines measures from five groups: mortality, safety of care, readmission, patient experience, and timely and effective care. A hospital must report enough measures in enough groups to be rated; otherwise the rating is "Not Available". Star ratings are a summary and can hide variation between conditions, so condition-level measures should be checked before drawing conclusions about a specific service line.

## CMS Certification Number (CCN)
The CCN, shown as Facility ID in the files, is the six-character hospital identifier shared by all CMS datasets. It must be stored as text: spreadsheet tools often drop the leading zero, which breaks joins. The warehouse pads every CCN to six characters with dw.norm_ccn.

## Suppressed and unavailable values
CMS writes text such as "Not Available", "Not Applicable", "N/A" and "Too Few to Report" in place of numbers when a hospital has too few cases, did not submit data, or the measure does not apply. These are missing values, not zeros. The warehouse converts them to NULL, and averages exclude them. A footnote column explains why a value is missing; the meaning of each footnote number is in the CMS footnote crosswalk.

## Measurement periods
Different measures cover different periods (for example, multi-year discharge periods for readmissions and mortality, and a recent four-quarter period for HCAHPS). Comparisons across measures should mention that the periods differ. The warehouse stores each row's period in dw.dim_period.

## Averages in this warehouse
State and condition summaries in the bi schema use simple, unweighted averages across hospitals that report a value. They are not volume-weighted and are not official CMS state rates.
