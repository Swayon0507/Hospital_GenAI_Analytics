"""Test setup: builds the warehouse from the synthetic fixtures into a
separate test database (TEST_DATABASE_URL), so tests never touch real data."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["HPA_DATA_SOURCE"] = "fixtures"

TEST_URL = os.getenv("TEST_DATABASE_URL", "postgresql+psycopg2://postgres@localhost:5432/hospital_dw_test")


def _ensure_database(url: str) -> None:
    base, name = url.rsplit("/", 1)
    admin = create_engine(base + "/postgres", isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        if not conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name}).scalar():
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def warehouse():
    """A freshly built warehouse on the synthetic fixtures."""
    from hpa import config, pipeline

    if not (config.FIXTURE_DIR / "Hospital_General_Information.csv").exists():
        import runpy

        runpy.run_path(str(ROOT / "scripts" / "make_fixtures.py"), run_name="__main__")
    _ensure_database(TEST_URL)
    eng = create_engine(TEST_URL)
    pipeline.stage(eng)
    pipeline.build(eng)
    yield eng
    eng.dispose()


def rebuild(eng) -> None:
    from hpa import pipeline

    pipeline.stage(eng)
    pipeline.build(eng)
