"""Generate SYNTHETIC CMS-format CSVs for offline development and tests.

The files copy the real CMS column headers, measure IDs and messy values
("Not Available", "Too Few to Report", "N/A"), but every hospital and number
is invented. Never report findings from these files.

    python scripts/make_fixtures.py            # writes data/fixtures/*.csv
"""
from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "fixtures"

STATES = {
    "NY": ("NEW YORK", 30), "CA": ("CALIFORNIA", 34), "TX": ("TEXAS", 30),
    "FL": ("FLORIDA", 24), "PA": ("PENNSYLVANIA", 20), "OH": ("OHIO", 18),
    "IL": ("ILLINOIS", 16), "MA": ("MASSACHUSETTS", 12), "GA": ("GEORGIA", 14),
    "MI": ("MICHIGAN", 14), "AZ": ("ARIZONA", 10), "MD": ("MARYLAND", 8),
}
STATE_PREFIX = {"NY": "33", "CA": "05", "TX": "45", "FL": "10", "PA": "39", "OH": "36",
                "IL": "14", "MA": "22", "GA": "11", "MI": "23", "AZ": "03", "MD": "21"}
TYPES = [("Acute Care Hospitals", 0.82), ("Critical Access Hospitals", 0.15),
         ("Acute Care - Veterans Administration", 0.03)]
OWNERSHIP = [("Voluntary non-profit - Private", 0.50), ("Proprietary", 0.20),
             ("Government - Hospital District or Authority", 0.10),
             ("Voluntary non-profit - Church", 0.10), ("Government - Local", 0.06),
             ("Government - State", 0.04)]
NAMES_A = ["ST. MARY", "MERCY", "GOOD SAMARITAN", "RIVERSIDE", "LAKESHORE", "UNIVERSITY",
           "MEMORIAL", "PROVIDENCE", "HIGHLAND", "VALLEY", "COMMUNITY", "BAPTIST",
           "SUMMIT", "NORTHSIDE", "PINEWOOD", "CEDAR RIDGE", "HARBOR", "GRACE"]
NAMES_B = ["MEDICAL CENTER", "HOSPITAL", "REGIONAL MEDICAL CENTER", "GENERAL HOSPITAL",
           "HEALTH SYSTEM", "COMMUNITY HOSPITAL"]

HRRP_CONDITIONS = ["AMI", "HF", "PN", "COPD", "HIP-KNEE", "CABG"]
HRRP_BASE_RATE = {"AMI": 13.5, "HF": 20.0, "PN": 16.5, "COPD": 18.5, "HIP-KNEE": 4.2, "CABG": 10.5}

CD_MEASURES = [
    ("COMP_HIP_KNEE", "Rate of complications for hip/knee replacement patients", 2.4, "rate"),
    ("MORT_30_AMI", "Death rate for heart attack patients", 12.6, "rate"),
    ("MORT_30_CABG", "Death rate for CABG surgery patients", 3.1, "rate"),
    ("MORT_30_COPD", "Death rate for COPD patients", 9.0, "rate"),
    ("MORT_30_HF", "Death rate for heart failure patients", 11.5, "rate"),
    ("MORT_30_PN", "Death rate for pneumonia patients", 17.9, "rate"),
    ("MORT_30_STK", "Death rate for stroke patients", 13.6, "rate"),
    ("PSI_03", "Pressure ulcer rate", 0.55, "psi"),
    ("PSI_04", "Death rate among surgical inpatients with serious treatable complications", 165.0, "psi"),
    ("PSI_06", "Iatrogenic pneumothorax rate", 0.21, "psi"),
    ("PSI_08", "In-hospital fall-associated fracture rate", 0.09, "psi"),
    ("PSI_09", "Postoperative hemorrhage or hematoma rate", 2.4, "psi"),
    ("PSI_10", "Postoperative acute kidney injury requiring dialysis rate", 1.3, "psi"),
    ("PSI_11", "Postoperative respiratory failure rate", 5.5, "psi"),
    ("PSI_12", "Perioperative pulmonary embolism or deep vein thrombosis rate", 3.4, "psi"),
    ("PSI_13", "Postoperative sepsis rate", 4.6, "psi"),
    ("PSI_14", "Postoperative wound dehiscence rate", 0.85, "psi"),
    ("PSI_15", "Abdominopelvic accidental puncture or laceration rate", 1.1, "psi"),
    ("PSI_90", "CMS Medicare PSI 90: Patient safety and adverse events composite", 1.0, "psi"),
]

HCAHPS_STARS = [
    ("H_STAR_RATING", "Summary star rating"),
    ("H_COMP_1_STAR_RATING", "Nurse communication - star rating"),
    ("H_COMP_2_STAR_RATING", "Doctor communication - star rating"),
    ("H_COMP_3_STAR_RATING", "Staff responsiveness - star rating"),
    ("H_COMP_5_STAR_RATING", "Communication about medicines - star rating"),
    ("H_COMP_6_STAR_RATING", "Discharge information - star rating"),
    ("H_CLEAN_STAR_RATING", "Cleanliness - star rating"),
    ("H_QUIET_STAR_RATING", "Quietness - star rating"),
    ("H_HSP_RATING_STAR_RATING", "Overall hospital rating - star rating"),
    ("H_RECMND_STAR_RATING", "Recommend hospital - star rating"),
]
HCAHPS_PCTS = [
    ("H_HSP_RATING_9_10", "Patients who gave their hospital a rating of 9 or 10 on a scale from 0 (lowest) to 10 (highest)", 71),
    ("H_RECMND_DY", "Patients who reported YES, they would definitely recommend the hospital", 69),
    ("H_COMP_1_A_P", "Patients who reported that their nurses \"Always\" communicated well", 80),
]

ADDR = ["Facility ID", "Facility Name", "Address", "City/Town", "State", "ZIP Code",
        "County/Parish", "Telephone Number"]


def pick(rng, weighted):
    r, acc = rng.random(), 0.0
    for value, w in weighted:
        acc += w
        if r <= acc:
            return value
    return weighted[-1][0]


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def make_hospitals(rng):
    hospitals, seq = [], {}
    for st, (state_name, n) in STATES.items():
        for _ in range(n):
            seq[st] = seq.get(st, 0) + 1
            ccn = f"{STATE_PREFIX[st]}{seq[st]:04d}"
            htype = pick(rng, TYPES)
            name = f"{rng.choice(NAMES_A)} {rng.choice(NAMES_B)}"
            quality = rng.gauss(0, 1)  # latent quality, drives correlated measures
            hospitals.append({
                "ccn": ccn, "name": name, "state": st,
                "address": f"{rng.randint(10, 9999)} {rng.choice(['MAIN', 'OAK', 'PARK', 'LAKE', 'HILL'])} STREET",
                "city": f"{rng.choice(['SPRING', 'FAIR', 'GREEN', 'WEST', 'NORTH', 'MILL'])}{rng.choice(['FIELD', 'VIEW', 'VILLE', 'PORT', 'TOWN'])}",
                "zip": f"{rng.randint(10000, 99999)}",
                "county": rng.choice(["ADAMS", "FRANKLIN", "JEFFERSON", "LINCOLN", "MADISON", "WASHINGTON"]),
                "phone": f"({rng.randint(200, 989)}) {rng.randint(200, 989)}-{rng.randint(1000, 9999)}",
                "type": htype,
                "ownership": pick(rng, OWNERSHIP) if "Veterans" not in htype else "Veterans Health Administration",
                "quality": quality - (0.35 if pick(rng, [("x", 0.2), ("y", 0.8)]) == "x" else 0),
                "small": htype == "Critical Access Hospitals",
            })
    return hospitals


def fmt(x, nd=4):
    return f"{x:.{nd}f}"


def write(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
        w.writerow(header)
        w.writerows(rows)


def main(seed: int = 2026) -> None:
    rng = random.Random(seed)
    hospitals = make_hospitals(rng)

    # ---- Hospital General Information
    gi_header = ADDR + [
        "Hospital Type", "Hospital Ownership", "Emergency Services",
        "Meets criteria for birthing friendly designation", "Hospital overall rating",
        "Hospital overall rating footnote", "MORT Group Measure Count", "Count of Facility MORT Measures",
        "Count of MORT Measures Better", "Count of MORT Measures No Different", "Count of MORT Measures Worse",
        "MORT Group Footnote", "Safety Group Measure Count", "Count of Facility Safety Measures",
        "Count of Safety Measures Better", "Count of Safety Measures No Different",
        "Count of Safety Measures Worse", "Safety Group Footnote", "READM Group Measure Count",
        "Count of Facility READM Measures", "Count of READM Measures Better",
        "Count of READM Measures No Different", "Count of READM Measures Worse", "READM Group Footnote",
        "Pt Exp Group Measure Count", "Count of Facility Pt Exp Measures", "Pt Exp Group Footnote",
        "TE Group Measure Count", "Count of Facility TE Measures", "TE Group Footnote"]
    gi_rows = []
    for h in hospitals:
        rated = not (h["small"] and rng.random() < 0.6) and "Veterans" not in h["type"]
        rating = str(int(clamp(round(3 + 1.1 * h["quality"] + rng.gauss(0, 0.6)), 1, 5))) if rated else "Not Available"
        footnote = "" if rated else "16"
        na = "Not Available"
        gi_rows.append([
            h["ccn"], h["name"], h["address"], h["city"], h["state"], h["zip"], h["county"], h["phone"],
            h["type"], h["ownership"], "Yes" if not h["small"] or rng.random() < 0.7 else "No",
            "Y" if rng.random() < 0.4 else "", rating, footnote,
            "7", str(rng.randint(2, 7)) if rated else na, str(rng.randint(0, 1)) if rated else na,
            str(rng.randint(2, 6)) if rated else na, str(rng.randint(0, 1)) if rated else na, "",
            "8", str(rng.randint(3, 8)) if rated else na, str(rng.randint(0, 2)) if rated else na,
            str(rng.randint(2, 6)) if rated else na, str(rng.randint(0, 1)) if rated else na, "",
            "11", str(rng.randint(5, 11)) if rated else na, str(rng.randint(0, 2)) if rated else na,
            str(rng.randint(3, 9)) if rated else na, str(rng.randint(0, 2)) if rated else na, "",
            "8", str(rng.randint(6, 8)) if rated else na, "", "12", str(rng.randint(4, 12)) if rated else na, "",
        ])
    write(OUT / "Hospital_General_Information.csv", gi_header, gi_rows)

    # ---- HRRP (Critical Access Hospitals are not in HRRP; Maryland is exempt)
    hrrp_header = ["Facility Name", "Facility ID", "State", "Measure Name", "Number of Discharges",
                   "Footnote", "Excess Readmission Ratio", "Predicted Readmission Rate",
                   "Expected Readmission Rate", "Number of Readmissions", "Start Date", "End Date"]
    hrrp_rows = []
    hrrp_hosp = [h for h in hospitals if h["type"] == "Acute Care Hospitals" and h["state"] != "MD"]
    # Two hospitals that appear in HRRP but not in General Information (orphans to handle)
    orphans = [{"ccn": "459990", "name": "WESTGATE SURGICAL HOSPITAL", "state": "TX", "quality": 0.0},
               {"ccn": "109990", "name": "COASTAL BEHAVIORAL MEDICAL CENTER", "state": "FL", "quality": -0.5}]
    for h in hrrp_hosp + orphans:
        for cond in HRRP_CONDITIONS:
            if cond == "CABG" and rng.random() < 0.55:
                continue  # many hospitals do not perform CABG; row omitted
            base = HRRP_BASE_RATE[cond]
            discharges = int(abs(rng.gauss(260, 180))) + 5
            measure = f"READM-30-{cond}-HRRP"
            if discharges < 25:
                hrrp_rows.append([h["name"], h["ccn"], h["state"], measure, "N/A", "1", "N/A", "N/A", "N/A",
                                  "N/A", "07/01/2021", "06/30/2024"])
                continue
            err = clamp(1.0 - 0.035 * h["quality"] + rng.gauss(0, 0.045) + (0.02 if cond == "HF" else 0), 0.72, 1.32)
            expected = base * clamp(rng.gauss(1, 0.05), 0.85, 1.15)
            predicted = expected * err
            readm = round(discharges * predicted / 100)
            hrrp_rows.append([h["name"], h["ccn"], h["state"], measure, str(discharges), "",
                              fmt(err), fmt(predicted), fmt(expected),
                              "Too Few to Report" if readm < 11 else str(readm), "07/01/2021", "06/30/2024"])
    write(OUT / "FY_2026_Hospital_Readmissions_Reduction_Program_Hospital.csv", hrrp_header, hrrp_rows)

    # ---- Complications and Deaths
    cd_header = ADDR + ["Measure ID", "Measure Name", "Compared to National", "Denominator", "Score",
                        "Lower Estimate", "Higher Estimate", "Footnote", "Start Date", "End Date"]
    cd_rows = []
    for h in hospitals:
        addr = [h["ccn"], h["name"], h["address"], h["city"], h["state"], h["zip"], h["county"], h["phone"]]
        for mid, mname, base, kind in CD_MEASURES:
            start, end = ("07/01/2021", "06/30/2024") if kind == "rate" else ("07/01/2022", "06/30/2024")
            denom = int(abs(rng.gauss(300, 220)))
            if h["small"] and rng.random() < 0.7 or denom < 25:
                cd_rows.append(addr + [mid, mname, "Number of Cases Too Small", "Not Available", "Not Available",
                                       "Not Available", "Not Available", "1", start, end])
                continue
            score = base * clamp(1 - 0.06 * h["quality"] + rng.gauss(0, 0.08), 0.6, 1.6)
            spread = base * 0.18
            lo, hi = score - spread, score + spread
            if hi < base:
                comp = "Better Than the National Rate" if kind == "rate" else "Better Than the National Value"
            elif lo > base:
                comp = "Worse Than the National Rate" if kind == "rate" else "Worse Than the National Value"
            else:
                comp = "No Different Than the National Rate" if kind == "rate" else "No Different Than the National Value"
            nd = 1 if kind == "rate" else 2
            cd_rows.append(addr + [mid, mname, comp, str(denom), f"{score:.{nd}f}", f"{lo:.{nd}f}",
                                   f"{hi:.{nd}f}", "", start, end])
    write(OUT / "Complications_and_Deaths-Hospital.csv", cd_header, cd_rows)

    # ---- HCAHPS
    hc_header = ADDR + ["HCAHPS Measure ID", "HCAHPS Question", "HCAHPS Answer Description",
                        "Patient Survey Star Rating", "Patient Survey Star Rating Footnote",
                        "HCAHPS Answer Percent", "HCAHPS Answer Percent Footnote", "HCAHPS Linear Mean Value",
                        "Number of Completed Surveys", "Number of Completed Surveys Footnote",
                        "Survey Response Rate Percent", "Survey Response Rate Percent Footnote",
                        "Start Date", "End Date"]
    hc_rows = []
    for h in hospitals:
        addr = [h["ccn"], h["name"], h["address"], h["city"], h["state"], h["zip"], h["county"], h["phone"]]
        surveys = int(abs(rng.gauss(700, 500))) + 20
        rr = clamp(rng.gauss(21, 6), 4, 45)
        few = surveys < 100
        for mid, q in HCAHPS_STARS:
            star = "Not Available" if few else str(int(clamp(round(3 + 1.0 * h["quality"] + rng.gauss(0, 0.8)), 1, 5)))
            hc_rows.append(addr + [mid, q, q, star, "15" if few else "", "Not Applicable", "", "Not Applicable",
                                   str(surveys), "", f"{rr:.0f}", "", "07/01/2024", "06/30/2025"])
        for mid, q, base in HCAHPS_PCTS:
            pct = "Not Available" if few else str(int(clamp(round(base + 6 * h["quality"] + rng.gauss(0, 4)), 30, 98)))
            hc_rows.append(addr + [mid, q, q, "Not Applicable", "", pct, "15" if few else "", "Not Applicable",
                                   str(surveys), "", f"{rr:.0f}", "", "07/01/2024", "06/30/2025"])
    write(OUT / "HCAHPS-Hospital.csv", hc_header, hc_rows)

    # ---- MSPB
    ms_header = ADDR + ["Measure ID", "Measure Name", "Score", "Footnote", "Start Date", "End Date"]
    ms_rows = []
    for h in hospitals:
        addr = [h["ccn"], h["name"], h["address"], h["city"], h["state"], h["zip"], h["county"], h["phone"]]
        if h["small"] or "Veterans" in h["type"] or h["state"] == "MD" and rng.random() < 0.5:
            ms_rows.append(addr + ["MSPB-1", "Medicare hospital spending per patient (Medicare Spending per Beneficiary)",
                                   "Not Available", "5", "01/01/2024", "12/31/2024"])
            continue
        state_adj = {"TX": 0.04, "FL": 0.05, "NY": 0.02, "MA": -0.02, "AZ": -0.03, "MI": 0.01}.get(h["state"], 0)
        score = clamp(1.0 + state_adj - 0.015 * h["quality"] + rng.gauss(0, 0.06), 0.75, 1.3)
        ms_rows.append(addr + ["MSPB-1", "Medicare hospital spending per patient (Medicare Spending per Beneficiary)",
                               f"{score:.2f}", "", "01/01/2024", "12/31/2024"])
    write(OUT / "Medicare_Hospital_Spending_Per_Patient-Hospital.csv", ms_header, ms_rows)

    print(f"Wrote synthetic fixtures for {len(hospitals)} hospitals to {OUT}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2026)
