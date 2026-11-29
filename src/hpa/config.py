"""Central configuration: paths, environment variables and dataset registry."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

try:  # .env is optional
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
SQL_DIR = ROOT / "sql"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
FIXTURE_DIR = DATA_DIR / "fixtures"
DOCS_DIR = DATA_DIR / "docs"
KNOWLEDGE_DIR = ROOT / "knowledge"
REPORTS_DIR = ROOT / "reports"
EVAL_DIR = ROOT / "eval"


def env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    return value if value not in (None, "") else default


DATABASE_URL = env("DATABASE_URL", "postgresql+psycopg2://postgres@localhost:5432/hospital_dw")
# The assistant falls back to the admin URL but still runs every query in a
# READ ONLY transaction (see assistant/sql_agent.py).
ASSISTANT_DATABASE_URL = env("ASSISTANT_DATABASE_URL", DATABASE_URL)
DATA_SOURCE = env("HPA_DATA_SOURCE", "cms")


@lru_cache
def datasets() -> dict:
    with open(CONFIG_DIR / "datasets.yaml") as f:
        return yaml.safe_load(f)


def raw_dir() -> Path:
    """Folder the loaders read CSVs from, based on HPA_DATA_SOURCE."""
    return FIXTURE_DIR if env("HPA_DATA_SOURCE", DATA_SOURCE) == "fixtures" else RAW_DIR
