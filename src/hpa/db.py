"""Database helpers."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from . import config


def engine(url: str | None = None) -> Engine:
    return create_engine(url or config.DATABASE_URL, future=True)


def run_sql_file(eng: Engine, path: Path) -> None:
    """Run a .sql file. Statements are separated by semicolons at line end."""
    sql = path.read_text()
    raw = eng.raw_connection()
    try:
        with raw.cursor() as cur:
            cur.execute(sql)  # no parameters, so '%' in LIKE patterns is literal
        raw.commit()
    except Exception:
        raw.rollback()
        raise
    finally:
        raw.close()


def query_df(eng: Engine, sql: str, params: dict | None = None) -> pd.DataFrame:
    with eng.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def scalar(eng: Engine, sql: str):
    with eng.connect() as conn:
        return conn.execute(text(sql)).scalar()
