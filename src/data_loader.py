"""Data loading and DuckDB connection helpers."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import duckdb
import pandas as pd

from src.config import (
    DUCKDB_PATH,
    RAW_COST_SHEET_FILE,
    RAW_CUSTOMERS_FILE,
    RAW_EXPERIMENT_FILE,
    RAW_ORDERS_FILE,
    RAW_RIDER_COST_FILE,
    RAW_RIDERS_FILE,
    RAW_STORES_FILE,
    ensure_directories,
    load_cost_sheet,
)

logger = logging.getLogger(__name__)


def get_duckdb_connection(db_path: Optional[Path] = DUCKDB_PATH, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Create and return a DuckDB connection.

    Use ``db_path=None`` for an isolated in-memory database (ideal for tests).
    """
    if db_path is None:
        return duckdb.connect(database=":memory:")
    ensure_directories()
    return duckdb.connect(database=str(db_path), read_only=read_only)


def verify_raw_files_exist() -> None:
    """Verify all mandatory raw dataset files are present."""
    required = [
        RAW_ORDERS_FILE,
        RAW_CUSTOMERS_FILE,
        RAW_STORES_FILE,
        RAW_RIDERS_FILE,
        RAW_EXPERIMENT_FILE,
        RAW_COST_SHEET_FILE,
        RAW_RIDER_COST_FILE,
    ]
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        raise FileNotFoundError(
            "Missing required raw dataset files:\n  - " + "\n  - ".join(missing)
        )


def load_raw_tables() -> dict[str, pd.DataFrame]:
    """Load dimension and cost tables into pandas DataFrames (for inspection/tests)."""
    verify_raw_files_exist()
    logger.info("Loading raw dimension and cost files")
    return {
        "customers": pd.read_csv(RAW_CUSTOMERS_FILE, parse_dates=["signup_date"]),
        "stores": pd.read_csv(RAW_STORES_FILE),
        "riders": pd.read_csv(RAW_RIDERS_FILE),
        "experiment": pd.read_csv(RAW_EXPERIMENT_FILE, parse_dates=["assigned_at"]),
        "rider_cost": pd.read_csv(RAW_RIDER_COST_FILE),
        "cost_sheet": load_cost_sheet(),
    }


def load_sql_file(sql_path: Path) -> str:
    """Read a SQL file from disk as UTF-8 text."""
    if not sql_path.exists():
        raise FileNotFoundError(f"SQL file not found: {sql_path}")
    return sql_path.read_text(encoding="utf-8")


def execute_sql_script(con: duckdb.DuckDBPyConnection, sql_path: Path) -> None:
    """Execute a multi-statement SQL script in DuckDB."""
    logger.info("Executing SQL script: %s", sql_path.name)
    sql_text = load_sql_file(sql_path)
    con.execute(sql_text)


def load_table_df(con: duckdb.DuckDBPyConnection, table_name: str) -> pd.DataFrame:
    """Return a DuckDB table as a pandas DataFrame."""
    return con.execute(f"SELECT * FROM {table_name}").fetchdf()
