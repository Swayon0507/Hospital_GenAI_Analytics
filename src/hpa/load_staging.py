"""Load raw CMS CSVs into the `staging` schema exactly as published.

Every column is stored as TEXT so nothing is lost before validation; type
conversion and cleaning happen in SQL (sql/10_dimensions.sql, sql/20_facts.sql).
The row count of every file is written to audit.load_log so the data-quality
tests can reconcile the warehouse against the source CSVs.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from . import config


def snake(col: str) -> str:
    col = col.strip().lower()
    col = re.sub(r"[^a-z0-9]+", "_", col)
    return col.strip("_")


def read_cms_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    df.columns = [snake(c) for c in df.columns]
    # Normalise whitespace; keep CMS text codes such as "Not Available" as-is.
    for c in df.columns:
        df[c] = df[c].str.strip()
    df = df.replace({"": None})
    return df


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_all(eng: Engine, source_dir: Path | None = None) -> dict[str, int]:
    source_dir = source_dir or config.raw_dir()
    counts: dict[str, int] = {}
    with eng.begin() as conn:
        conn.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS staging; CREATE SCHEMA IF NOT EXISTS audit;")
        conn.exec_driver_sql(
            """CREATE TABLE IF NOT EXISTS audit.load_log (
                   dataset     text PRIMARY KEY,
                   source_file text NOT NULL,
                   source_rows integer NOT NULL,
                   sha256      text NOT NULL,
                   data_source text NOT NULL,
                   loaded_at   timestamptz NOT NULL DEFAULT now())"""
        )
    for key, ds in config.datasets()["datasets"].items():
        path = source_dir / ds["file"]
        if not path.exists():
            raise FileNotFoundError(
                f"{path} is missing. Run `python -m hpa.download` or set HPA_DATA_SOURCE=fixtures."
            )
        df = read_cms_csv(path)
        df.to_sql(key, eng, schema="staging", if_exists="replace", index=False, chunksize=5000, method="multi")
        counts[key] = len(df)
        with eng.begin() as conn:
            conn.execute(
                text(
                    """INSERT INTO audit.load_log (dataset, source_file, source_rows, sha256, data_source)
                       VALUES (:d, :f, :n, :s, :src)
                       ON CONFLICT (dataset) DO UPDATE SET source_file = EXCLUDED.source_file,
                           source_rows = EXCLUDED.source_rows, sha256 = EXCLUDED.sha256,
                           data_source = EXCLUDED.data_source, loaded_at = now()"""
                ),
                {"d": key, "f": ds["file"], "n": len(df), "s": file_sha256(path),
                 "src": "fixtures" if source_dir == config.FIXTURE_DIR else "cms"},
            )
        print(f"  staging.{key:<22} {len(df):>7,} rows  <- {path.name}")
    return counts
