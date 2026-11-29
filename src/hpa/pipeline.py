"""End-to-end pipeline: download -> staging -> warehouse -> data-quality checks.

    python -m hpa.pipeline all                 # stage + build + dq (files already downloaded)
    python -m hpa.pipeline all --download      # also download from CMS first
    python -m hpa.pipeline build               # rebuild dw/bi from staging only
    python -m hpa.pipeline dq                  # run data-quality checks only
    python -m hpa.pipeline reader --password X # create the read-only assistant role
"""
from __future__ import annotations

import argparse
import sys
import time

from . import config, db
from .load_staging import load_all

BUILD_FILES = ["01_schemas.sql", "10_dimensions.sql", "20_facts.sql", "30_views.sql"]


def stage(eng) -> None:
    print(f"Loading CSVs from {config.raw_dir()} into staging ...")
    load_all(eng)


def build(eng) -> None:
    for name in BUILD_FILES:
        t = time.time()
        db.run_sql_file(eng, config.SQL_DIR / name)
        print(f"  ran sql/{name:<20} ({time.time() - t:.1f}s)")
    for tbl in ["dim_hospital", "dim_measure", "dim_period", "fact_readmission", "fact_outcome",
                "fact_patient_experience", "fact_spending"]:
        print(f"  dw.{tbl:<24} {db.scalar(eng, f'SELECT count(*) FROM dw.{tbl}'):>7,} rows")


def run_dq(eng) -> bool:
    from .dq.checks import run_checks, write_report

    results, run_id = run_checks(eng)
    path = write_report(results, run_id)
    failed = [r for r in results if not r.passed and r.severity == "error"]
    warned = [r for r in results if not r.passed and r.severity == "warning"]
    print(f"Data-quality: {len(results)} checks, {len(failed)} errors, {len(warned)} warnings -> {path}")
    for r in failed + warned:
        print(f"  [{r.severity.upper()}] {r.check_id}: expected {r.expected}, observed {r.observed}")
    return not failed


def create_reader(eng, password: str) -> None:
    import psycopg2.extensions as ext

    sql = (config.SQL_DIR / "40_readonly_role.sql").read_text()
    sql = sql.replace(":reader_password", ext.QuotedString(password).getquoted().decode())
    raw = eng.raw_connection()
    try:
        with raw.cursor() as cur:
            cur.execute(sql)
        raw.commit()
    finally:
        raw.close()
    print("Created role hpa_reader (read-only). Set ASSISTANT_DATABASE_URL to use it.")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("step", choices=["all", "stage", "build", "dq", "reader"])
    p.add_argument("--download", action="store_true", help="download CMS files before staging")
    p.add_argument("--password", help="password for the read-only role (reader step)")
    args = p.parse_args(argv)
    eng = db.engine()

    if args.step == "reader":
        if not args.password:
            p.error("--password is required for the reader step")
        create_reader(eng, args.password)
        return 0
    if args.download:
        from .download import main as download_main

        download_main([])
    if args.step in ("all", "stage"):
        stage(eng)
    if args.step in ("all", "build"):
        build(eng)
    if args.step in ("all", "dq"):
        return 0 if run_dq(eng) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
