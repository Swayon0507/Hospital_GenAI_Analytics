"""Generate the Power BI Project (PBIP) for the hospital dashboard.

    python powerbi/make_pbip.py        # writes powerbi/HospitalPerformance/

Output (open HospitalPerformance.pbip in Power BI Desktop, then Home > Refresh):
  HospitalPerformance.pbip
  HospitalPerformance.SemanticModel/   TMDL: PostgreSQL connection, 9 tables, relationships, measures
  HospitalPerformance.Report/          four empty, named pages to build the visuals on

The model has no data until the first refresh (no cache.abf). The server and
database are model parameters (PgServer, PgDatabase), editable under
Transform data > Edit parameters.
"""
from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path

NAME = "HospitalPerformance"
OUT = Path(__file__).resolve().parent / NAME
NS = uuid.UUID("6f1c2a4e-0b7d-4c1e-9a55-3d2f8e7b9c10")  # stable GUIDs between runs


def gid(*parts: str) -> str:
    return str(uuid.uuid5(NS, "/".join(parts)))


# ---------------------------------------------------------------- tables (must match sql/10 and sql/20)
# (column, dataType, options) ; options: hidden, category, fmt
S, I, D, B, T = "string", "int64", "double", "boolean", "dateTime"
TABLES: dict[str, list[tuple]] = {
    "dim_state": [("state_code", S), ("state_name", S, {"category": "StateOrProvince"}), ("region", S)],
    "dim_condition": [("condition_code", S), ("condition_name", S), ("in_hrrp", B)],
    "dim_hospital": [
        ("hospital_key", I, {"hidden": True}), ("ccn", S), ("hospital_name", S), ("address", S),
        ("city", S, {"category": "City"}), ("state_code", S), ("zip_code", S, {"category": "PostalCode"}),
        ("county", S), ("phone", S), ("hospital_type", S), ("ownership", S), ("ownership_group", S),
        ("emergency_services", B), ("birthing_friendly", B), ("overall_star_rating", I),
        ("overall_rating_footnote", S), ("mort_measures_worse", I), ("safety_measures_worse", I),
        ("readm_measures_worse", I), ("in_general_info", B)],
    "dim_measure": [("measure_id", S), ("measure_name", S), ("measure_family", S), ("condition_code", S),
                    ("source_dataset", S), ("higher_is_better", B), ("unit", S)],
    "dim_period": [("period_key", I, {"hidden": True}), ("start_date", T, {"fmt": "yyyy-mm-dd"}),
                   ("end_date", T, {"fmt": "yyyy-mm-dd"}), ("label", S)],
    "fact_readmission": [
        ("hospital_key", I, {"hidden": True}), ("measure_id", S), ("condition_code", S),
        ("period_key", I, {"hidden": True}), ("number_of_discharges", I), ("excess_readmission_ratio", D, {"fmt": "0.0000"}),
        ("predicted_readmission_rate", D, {"fmt": "0.00"}), ("expected_readmission_rate", D, {"fmt": "0.00"}),
        ("number_of_readmissions", I), ("readmissions_too_few", B), ("footnote", S), ("is_excess", B)],
    "fact_outcome": [
        ("hospital_key", I, {"hidden": True}), ("measure_id", S), ("condition_code", S),
        ("period_key", I, {"hidden": True}), ("compared_to_national", S), ("denominator", I),
        ("score", D, {"fmt": "0.00"}), ("lower_estimate", D, {"fmt": "0.00"}), ("higher_estimate", D, {"fmt": "0.00"}),
        ("footnote", S)],
    "fact_patient_experience": [
        ("hospital_key", I, {"hidden": True}), ("measure_id", S), ("period_key", I, {"hidden": True}),
        ("star_rating", I), ("answer_percent", D, {"fmt": "0.0"}), ("linear_mean_value", D, {"fmt": "0.0"}),
        ("completed_surveys", I), ("response_rate_pct", D, {"fmt": "0.0"}), ("footnote", S)],
    "fact_spending": [("hospital_key", I, {"hidden": True}), ("measure_id", S),
                      ("period_key", I, {"hidden": True}), ("mspb_ratio", D, {"fmt": "0.00"}), ("footnote", S)],
}

# (from table.column, to table.column) — all many-to-one, single direction
RELATIONSHIPS = [
    ("fact_readmission.hospital_key", "dim_hospital.hospital_key"),
    ("fact_outcome.hospital_key", "dim_hospital.hospital_key"),
    ("fact_patient_experience.hospital_key", "dim_hospital.hospital_key"),
    ("fact_spending.hospital_key", "dim_hospital.hospital_key"),
    ("dim_hospital.state_code", "dim_state.state_code"),
    ("fact_readmission.condition_code", "dim_condition.condition_code"),
    ("fact_outcome.condition_code", "dim_condition.condition_code"),
    ("fact_readmission.measure_id", "dim_measure.measure_id"),
    ("fact_outcome.measure_id", "dim_measure.measure_id"),
    ("fact_patient_experience.measure_id", "dim_measure.measure_id"),
    ("fact_spending.measure_id", "dim_measure.measure_id"),
    ("fact_readmission.period_key", "dim_period.period_key"),
    ("fact_outcome.period_key", "dim_period.period_key"),
    ("fact_patient_experience.period_key", "dim_period.period_key"),
    ("fact_spending.period_key", "dim_period.period_key"),
]

# (name, DAX, formatString, folder)
MEASURES = [
    ("Hospitals", "DISTINCTCOUNT ( dim_hospital[hospital_key] )", "#,0", "Counts"),
    ("Rated Hospitals", "CALCULATE ( [Hospitals], NOT ISBLANK ( dim_hospital[overall_star_rating] ) )", "#,0", "Counts"),
    ("Avg Excess Readmission Ratio", "AVERAGE ( fact_readmission[excess_readmission_ratio] )", "0.000", "Readmissions"),
    ("Conditions Reported", "COUNT ( fact_readmission[excess_readmission_ratio] )", "#,0", "Readmissions"),
    ("Conditions in Excess", "CALCULATE ( COUNTROWS ( fact_readmission ), fact_readmission[is_excess] = TRUE () )", "#,0", "Readmissions"),
    ("% Conditions in Excess", "DIVIDE ( [Conditions in Excess], [Conditions Reported] )", "0.0%", "Readmissions"),
    ("Hospitals with Any Excess",
     "CALCULATE ( DISTINCTCOUNT ( fact_readmission[hospital_key] ), fact_readmission[is_excess] = TRUE () )", "#,0", "Readmissions"),
    ("% Hospitals with Any Excess",
     "DIVIDE (\n[Hospitals with Any Excess],\nCALCULATE ( DISTINCTCOUNT ( fact_readmission[hospital_key] ), NOT ISBLANK ( fact_readmission[excess_readmission_ratio] ) )\n)",
     "0.0%", "Readmissions"),
    ("ERR vs National",
     "[Avg Excess Readmission Ratio]\n- CALCULATE ( [Avg Excess Readmission Ratio], REMOVEFILTERS ( dim_hospital ), REMOVEFILTERS ( dim_state ) )",
     "+0.000;-0.000;0.000", "Readmissions"),
    ("State Rank by ERR",
     "IF (\nHASONEVALUE ( dim_state[state_name] ),\nRANKX ( ALLSELECTED ( dim_state[state_name] ), [Avg Excess Readmission Ratio], , DESC, DENSE )\n)",
     "0", "Readmissions"),
    ("Worst Condition",
     "VAR t = ADDCOLUMNS ( VALUES ( dim_condition[condition_name] ), \"@err\", [Avg Excess Readmission Ratio] )\n"
     "VAR top1 = TOPN ( 1, FILTER ( t, NOT ISBLANK ( [@err] ) ), [@err], DESC )\n"
     "RETURN MAXX ( top1, dim_condition[condition_name] )", None, "Readmissions"),
    ("Total Readmissions", "SUM ( fact_readmission[number_of_readmissions] )", "#,0", "Readmissions"),
    ("Total Discharges", "SUM ( fact_readmission[number_of_discharges] )", "#,0", "Readmissions"),
    ("Avg Overall Star Rating", "AVERAGE ( dim_hospital[overall_star_rating] )", "0.00", "Quality ratings"),
    ("Avg HCAHPS Summary Star",
     "CALCULATE ( AVERAGE ( fact_patient_experience[star_rating] ), fact_patient_experience[measure_id] = \"H_STAR_RATING\" )",
     "0.00", "Quality ratings"),
    ("% Definitely Recommend",
     "DIVIDE (\nCALCULATE ( AVERAGE ( fact_patient_experience[answer_percent] ), fact_patient_experience[measure_id] = \"H_RECMND_DY\" ),\n100\n)",
     "0.0%", "Quality ratings"),
    ("% Rated 9 or 10",
     "DIVIDE (\nCALCULATE ( AVERAGE ( fact_patient_experience[answer_percent] ), fact_patient_experience[measure_id] = \"H_HSP_RATING_9_10\" ),\n100\n)",
     "0.0%", "Quality ratings"),
    ("Safety Measures Worse",
     "CALCULATE (\nCOUNTROWS ( fact_outcome ),\ndim_measure[measure_family] = \"PATIENT_SAFETY\",\nfact_outcome[compared_to_national] = \"Worse\"\n)",
     "#,0", "Mortality and safety"),
    ("Hospitals with Worse PSI 90",
     "CALCULATE (\nDISTINCTCOUNT ( fact_outcome[hospital_key] ),\nfact_outcome[measure_id] = \"PSI_90\",\nfact_outcome[compared_to_national] = \"Worse\"\n)",
     "#,0", "Mortality and safety"),
    ("HF 30-day Death Rate %",
     "DIVIDE ( CALCULATE ( AVERAGE ( fact_outcome[score] ), fact_outcome[measure_id] = \"MORT_30_HF\" ), 100 )",
     "0.0%", "Mortality and safety"),
    ("Avg 30-day Death Rate %",
     "DIVIDE ( CALCULATE ( AVERAGE ( fact_outcome[score] ), dim_measure[measure_family] = \"MORTALITY\" ), 100 )",
     "0.0%", "Mortality and safety"),
    ("Avg PSI 90", "CALCULATE ( AVERAGE ( fact_outcome[score] ), fact_outcome[measure_id] = \"PSI_90\" )", "0.00", "Mortality and safety"),
    ("Avg MSPB Ratio", "AVERAGE ( fact_spending[mspb_ratio] )", "0.000", "Spending"),
    ("Hospitals Above National Spending",
     "CALCULATE ( DISTINCTCOUNT ( fact_spending[hospital_key] ), fact_spending[mspb_ratio] > 1 )", "#,0", "Spending"),
    ("HRRP Risk Flag",
     "IF (\nHASONEVALUE ( dim_hospital[hospital_key] ),\nIF (\n[Conditions in Excess] > 0,\n\"Excess readmissions in \" & [Conditions in Excess] & \" condition(s)\",\n\"No conditions in excess\"\n)\n)",
     None, "Labels"),
    ("ERR Color",
     "SWITCH (\nTRUE (),\nISBLANK ( [Avg Excess Readmission Ratio] ), \"#BDBDBD\",\n[Avg Excess Readmission Ratio] > 1.02, \"#C0392B\",\n"
     "[Avg Excess Readmission Ratio] > 1.00, \"#E67E22\",\n\"#2E86AB\"\n)", None, "Labels"),
    ("Selected Context",
     "\"Showing \" & FORMAT ( [Hospitals], \"#,0\" ) & \" hospitals\"\n& IF (\nISFILTERED ( dim_state[state_name] ),\n"
     "\" in \" & CONCATENATEX ( VALUES ( dim_state[state_name] ), dim_state[state_name], \", \" )\n)", None, "Labels"),
]

PAGES = ["Executive summary", "State", "Hospital", "Condition"]


# ---------------------------------------------------------------- writers
def q(name: str) -> str:
    """Quote a TMDL object name when needed."""
    return name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) else "'" + name.replace("'", "''") + "'"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def table_tmdl(name: str, cols: list[tuple]) -> str:
    lines = [f"table {name}", f"\tlineageTag: {gid('table', name)}", ""]
    for col in cols:
        cname, dtype = col[0], col[1]
        opt = col[2] if len(col) > 2 else {}
        lines.append(f"\tcolumn {cname}")
        lines.append(f"\t\tdataType: {dtype}")
        if opt.get("hidden"):
            lines.append("\t\tisHidden")
        if opt.get("fmt"):
            lines.append(f"\t\tformatString: {opt['fmt']}")
        elif dtype == I:
            lines.append("\t\tformatString: 0")
        lines.append(f"\t\tlineageTag: {gid('column', name, cname)}")
        if opt.get("category"):
            lines.append(f"\t\tdataCategory: {opt['category']}")
        lines.append("\t\tsummarizeBy: none")
        lines.append(f"\t\tsourceColumn: {cname}")
        lines.append("")
        lines.append("\t\tannotation SummarizationSetBy = Automatic")
        lines.append("")
    col_list = ", ".join(f'"{c[0]}"' for c in cols)
    lines += [
        f"\tpartition {name} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        "\t\t\t\t    Source = PostgreSQL.Database(PgServer, PgDatabase),",
        f'\t\t\t\t    Data = Source{{[Schema="dw", Item="{name}"]}}[Data],',
        f"\t\t\t\t    Selected = Table.SelectColumns(Data, {{{col_list}}})",
        "\t\t\t\tin",
        "\t\t\t\t    Selected",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ]
    return "\n".join(lines)


def measures_tmdl() -> str:
    lines = ["table _Measures", f"\tlineageTag: {gid('table', '_Measures')}", ""]
    for name, dax, fmt, folder in MEASURES:
        if "\n" in dax:
            lines.append(f"\tmeasure {q(name)} =")
            lines += [f"\t\t\t{l}" for l in dax.split("\n")]
        else:
            lines.append(f"\tmeasure {q(name)} = {dax}")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tdisplayFolder: {folder}")
        lines.append(f"\t\tlineageTag: {gid('measure', name)}")
        lines.append("")
    lines += [
        "\tcolumn Dummy",
        "\t\tdataType: string",
        "\t\tisHidden",
        f"\t\tlineageTag: {gid('column', '_Measures', 'Dummy')}",
        "\t\tsummarizeBy: none",
        "\t\tsourceColumn: Dummy",
        "",
        "\tpartition _Measures = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        "\t\t\t\t    Source = #table(type table [Dummy = text], {})",
        "\t\t\t\tin",
        "\t\t\t\t    Source",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ]
    return "\n".join(lines)


def check_references() -> None:
    """Fail fast if a measure refers to a column or measure that does not exist."""
    cols = {(t, c[0]) for t, cs in TABLES.items() for c in cs}
    names = {m[0] for m in MEASURES}
    for name, dax, *_ in MEASURES:
        for t, c in re.findall(r"\b([a-z_]+)\[([A-Za-z0-9_@ %-]+)\]", dax):
            assert (t, c) in cols, f"measure {name!r}: unknown column {t}[{c}]"
        for ref in re.findall(r"(?<![\w\]])\[([^\]]+)\]", dax):
            assert ref in names or ref.startswith("@"), f"measure {name!r}: unknown measure [{ref}]"
    for a, b in RELATIONSHIPS:
        for side in (a, b):
            t, c = side.split(".")
            assert (t, c) in cols, f"relationship column {side} not in model"


def main() -> None:
    check_references()
    if OUT.exists():
        shutil.rmtree(OUT)
    sm = OUT / f"{NAME}.SemanticModel"
    rp = OUT / f"{NAME}.Report"

    write(OUT / f"{NAME}.pbip", json.dumps({
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True}}, indent=2))

    # ---- semantic model
    write(sm / "definition.pbism", json.dumps({"version": "4.0", "settings": {}}, indent=2))
    write(sm / ".platform", json.dumps({
        "metadata": {"type": "SemanticModel", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": gid("item", "semanticmodel")}}, indent=2))
    d = sm / "definition"
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1567\n")
    model = ["model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
             "\tsourceQueryCulture: en-US", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull",
             "", "annotation __PBI_TimeIntelligenceEnabled = 0", ""]
    model += [f"ref table {q(t)}" for t in ["_Measures", *TABLES]]
    write(d / "model.tmdl", "\n".join(model) + "\n")
    write(d / "expressions.tmdl", "\n".join([
        'expression PgServer = "localhost:5432" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"\tlineageTag: {gid('expr', 'PgServer')}", "", "\tannotation PBI_ResultType = Text", "",
        'expression PgDatabase = "hospital_dw" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"\tlineageTag: {gid('expr', 'PgDatabase')}", "", "\tannotation PBI_ResultType = Text", ""]))
    for t, cols in TABLES.items():
        write(d / "tables" / f"{t}.tmdl", table_tmdl(t, cols))
    write(d / "tables" / "_Measures.tmdl", measures_tmdl())
    rel = []
    for a, b in RELATIONSHIPS:
        rel += [f"relationship {gid('rel', a, b)}", f"\tfromColumn: {a}", f"\ttoColumn: {b}", ""]
    write(d / "relationships.tmdl", "\n".join(rel))

    # ---- report (PBIR-Legacy): empty named pages, visuals are added in Power BI Desktop
    sections = [{
        "name": f"page{i + 1}", "displayName": p, "displayOption": 1, "width": 1280, "height": 720,
        "ordinal": i, "config": "{}", "filters": "[]", "visualContainers": []} for i, p in enumerate(PAGES)]
    write(rp / "definition.pbir", json.dumps({
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}}, indent=2))
    write(rp / ".platform", json.dumps({
        "metadata": {"type": "Report", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": gid("item", "report")}}, indent=2))
    write(rp / "report.json", json.dumps({
        "config": json.dumps({"version": "5.43", "activeSectionIndex": 0}),
        "layoutOptimization": 0, "sections": sections}, indent=2))
    write(OUT / ".gitignore", "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
    print(f"Wrote {OUT}  ({len(TABLES)} tables, {len(RELATIONSHIPS)} relationships, {len(MEASURES)} measures)")


if __name__ == "__main__":
    main()
