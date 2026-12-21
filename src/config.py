"""Centralized configuration for the Zippto Night Owl analytics project.

All file paths, business constants, and timezone rules live here so that
cleaning, SQL, statistical tests, and the Streamlit dashboard stay consistent.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict

from dotenv import load_dotenv

load_dotenv()

# Project paths (relative to repo root — never hardcoded machine paths)
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = Path(os.getenv("ZIPPTO_DATA_DIR", PROJECT_ROOT / "data"))
RAW_DATA_DIR: Path = DATA_DIR / "raw"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
SQL_DIR: Path = PROJECT_ROOT / "sql"
OUTPUTS_DIR: Path = PROJECT_ROOT / "outputs"
REPORTS_DIR: Path = PROJECT_ROOT / "reports"

# Raw source files
RAW_ORDERS_FILE: Path = RAW_DATA_DIR / "orders.csv"
RAW_CUSTOMERS_FILE: Path = RAW_DATA_DIR / "customers.csv"
RAW_STORES_FILE: Path = RAW_DATA_DIR / "stores.csv"
RAW_RIDERS_FILE: Path = RAW_DATA_DIR / "riders.csv"
RAW_EXPERIMENT_FILE: Path = RAW_DATA_DIR / "experiment_assignment.csv"
RAW_COST_SHEET_FILE: Path = RAW_DATA_DIR / "cost_sheet.json"
RAW_RIDER_COST_FILE: Path = RAW_DATA_DIR / "cost_rider_by_hour.csv"

# Processed outputs (full row-level stays local; compact aggregates ship to Streamlit Cloud)
DUCKDB_PATH: Path = PROCESSED_DATA_DIR / "zippto.duckdb"
CLEAN_ORDERS_PARQUET: Path = PROCESSED_DATA_DIR / "orders_clean.parquet"
CLEAN_REFUNDS_PARQUET: Path = PROCESSED_DATA_DIR / "refunds_clean.parquet"
SUMMARY_METRICS_JSON: Path = PROCESSED_DATA_DIR / "summary_metrics.json"
AUDIT_TABLE_CSV: Path = PROCESSED_DATA_DIR / "agg_data_quality_audit.csv"

# Business calendar & definitions (IST = UTC+05:30)
IST_OFFSET_MINUTES: int = 330
ANALYSIS_START_DATE: str = "2026-08-03"  # Week 1 Monday
LAUNCH_TIMESTAMP_IST: str = "2026-09-28 00:00:00"  # Week 9 Monday 00:00 IST
LAUNCH_DATE_IST: str = "2026-09-28"
ANALYSIS_END_DATE_IST: str = "2026-11-22"  # Week 16 Sunday (56 post-launch days)
NIGHT_START_HOUR: int = 0   # inclusive
NIGHT_END_HOUR: int = 4     # exclusive (00:00 to 03:59:59 IST)
TOTAL_WEEKS: int = 16
PRE_LAUNCH_WEEKS: int = 8
POST_LAUNCH_WEEKS: int = 8

# Canonical city mapping discovered from orders.csv
CITY_MAPPING: Dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

CANONICAL_CITIES = ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad")

# Experiment parameters
TREATMENT_GROUP: str = "free_delivery"
CONTROL_GROUP: str = "control"
RANDOM_SEED: int = 42
BOOTSTRAP_ITERATIONS: int = 2000
ALPHA: float = 0.05

# Dashboard theme colors
COLORS = {
    "navy": "#0F1E36",
    "blue": "#2563EB",
    "blue_light": "#60A5FA",
    "green": "#16A34A",
    "green_light": "#DCFCE7",
    "red": "#DC2626",
    "red_light": "#FEE2E2",
    "amber": "#D97706",
    "slate": "#64748B",
    "bg": "#F8FAFC",
    "card": "#FFFFFF",
    "border": "#E2E8F0",
}


def load_cost_sheet(path: Path = RAW_COST_SHEET_FILE) -> dict:
    """Dynamically load cost assumptions from cost_sheet.json."""
    if not path.exists():
        raise FileNotFoundError(f"Cost sheet not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    required_keys = {
        "gross_margin_on_goods",
        "packaging_cost_per_order",
        "night_store_cost_per_store_per_night_inr",
    }
    missing = required_keys - set(data.keys())
    if missing:
        raise ValueError(f"cost_sheet.json missing required keys: {sorted(missing)}")
    return data


def ensure_directories() -> None:
    """Ensure runtime output directories exist."""
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
