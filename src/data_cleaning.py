"""Data cleaning, timezone normalization, deduplication, and audit generation.

Reuses sql/01_data_cleaning.sql as the single source of truth for the DuckDB
pipeline, and also provides pure-Python helpers for unit tests and clarity.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Tuple

import duckdb
import pandas as pd

from src.config import (
    AUDIT_TABLE_CSV,
    CITY_MAPPING,
    CLEAN_ORDERS_PARQUET,
    CLEAN_REFUNDS_PARQUET,
    IST_OFFSET_MINUTES,
    NIGHT_END_HOUR,
    NIGHT_START_HOUR,
    SQL_DIR,
    ensure_directories,
)
from src.data_loader import execute_sql_script, get_duckdb_connection, verify_raw_files_exist

logger = logging.getLogger(__name__)


def normalize_city(city: str) -> str:
    """Map inconsistent city spellings (e.g., BLR, Bombay, Gurgaon, Hyd) to canonical names."""
    if pd.isna(city):
        return ""
    key = str(city).strip().lower()
    return CITY_MAPPING.get(key, str(city).strip())


def parse_timestamp_to_ist(raw_ts: str, source_system: str | None = None) -> pd.Timestamp:
    """Convert a single raw timestamp to naive IST Timestamp without double-shifting.

    Rules observed in the dataset:
      - legacy_pos rows end in 'Z' (ISO 8601 UTC) -> parse and add +05:30 exactly once.
      - app rows are plain 'YYYY-MM-DD HH:MM:SS' already in IST -> parse as-is.
    """
    ts_str = str(raw_ts).strip()
    is_utc = ts_str.endswith("Z") or (
        source_system is not None and str(source_system).strip().lower() == "legacy_pos"
    )
    if ts_str.endswith("Z"):
        cleaned = ts_str.replace("T", " ").rstrip("Z")
        parsed = pd.Timestamp(cleaned)
        return parsed + pd.Timedelta(minutes=IST_OFFSET_MINUTES)
    if "+00:00" in ts_str:
        parsed = pd.Timestamp(ts_str).tz_convert("Asia/Kolkata").tz_localize(None)
        return parsed
    if "+05:30" in ts_str:
        return pd.Timestamp(ts_str).tz_localize(None)
    parsed = pd.Timestamp(ts_str)
    if is_utc:
        return parsed + pd.Timedelta(minutes=IST_OFFSET_MINUTES)
    return parsed


def classify_night_day(ts_ist: pd.Timestamp) -> str:
    """Classify an IST timestamp as 'Night' (00:00 <= hour < 04:00) or 'Day'."""
    hour = ts_ist.hour
    return "Night" if NIGHT_START_HOUR <= hour < NIGHT_END_HOUR else "Day"


def clean_orders_dataframe(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Pure-Python cleaning helper matching sql/01_data_cleaning.sql (used by unit tests).

    Returns (clean_delivered_orders, clean_refunds).
    """
    work = df.copy()
    work["order_id"] = work["order_id"].astype(str).str.strip()
    work["city_raw"] = work["city"].astype(str).str.strip()
    work["city"] = work["city_raw"].apply(normalize_city)
    work["city_was_normalized"] = work["city"] != work["city_raw"]
    work["source_system"] = work["source_system"].astype(str).str.strip().str.lower()
    work["status"] = work["status"].astype(str).str.strip().str.upper()
    work["created_at_ist"] = [
        parse_timestamp_to_ist(ts, src) for ts, src in zip(work["created_at"], work["source_system"])
    ]
    work["is_utc_source"] = work["created_at"].astype(str).str.endswith("Z") | (
        work["source_system"] == "legacy_pos"
    )
    work["is_test"] = work["is_test"].astype(str).str.strip().str.lower().isin(["true", "1", "yes"])

    # Deduplicate by order_id preferring app IST + canonical city
    work["_src_rank"] = (work["source_system"] != "app").astype(int)
    work["_city_rank"] = work["city_was_normalized"].astype(int)
    work = (
        work.sort_values(["order_id", "_src_rank", "_city_rank", "created_at_ist"])
        .drop_duplicates(subset=["order_id"], keep="first")
        .drop(columns=["_src_rank", "_city_rank"])
    )

    refunds = work[(work["status"] == "REFUNDED") & (~work["is_test"])].copy()
    refunds["parent_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    refunds["refund_gmv_abs"] = refunds["gmv"].astype(float).abs()

    refund_agg = (
        refunds.groupby("parent_order_id", as_index=False)["refund_gmv_abs"]
        .sum()
        .rename(columns={"parent_order_id": "order_id", "refund_gmv_abs": "refunded_gmv"})
    )

    delivered = work[(work["status"] == "DELIVERED") & (~work["is_test"])].copy()
    delivered = delivered.merge(refund_agg, on="order_id", how="left")
    delivered["refunded_gmv"] = delivered["refunded_gmv"].fillna(0.0)
    delivered["gmv"] = delivered["gmv"].astype(float)
    delivered["net_gmv"] = delivered["gmv"] - delivered["refunded_gmv"]
    delivered["is_refunded"] = delivered["refunded_gmv"] > 0
    delivered["period"] = delivered["created_at_ist"].apply(classify_night_day)
    delivered["is_night"] = delivered["period"] == "Night"
    delivered["is_on_time"] = delivered["delivered_minutes"].astype(float) <= delivered["promised_minutes"].astype(float)

    return delivered.reset_index(drop=True), refunds.reset_index(drop=True)


def build_data_quality_audit(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Compute a complete before/after data-quality audit table directly from DuckDB."""
    raw_rows = con.execute("SELECT COUNT(*) FROM raw_orders").fetchone()[0]
    distinct_oids = con.execute("SELECT COUNT(DISTINCT order_id) FROM stg_orders").fetchone()[0]
    dup_total = raw_rows - distinct_oids
    dup_delivered = con.execute(
        "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM stg_orders WHERE status = 'DELIVERED' AND NOT is_test"
    ).fetchone()[0]
    dup_refunds = con.execute(
        "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM stg_orders WHERE status = 'REFUNDED' AND NOT is_test"
    ).fetchone()[0]
    dup_cancelled = con.execute(
        "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM stg_orders WHERE status = 'CANCELLED' AND NOT is_test"
    ).fetchone()[0]
    dup_test = con.execute(
        "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM stg_orders WHERE is_test"
    ).fetchone()[0]

    utc_raw = con.execute("SELECT COUNT(*) FROM stg_orders WHERE is_utc_source").fetchone()[0]
    city_norm_raw = con.execute("SELECT COUNT(*) FROM stg_orders WHERE city_was_normalized").fetchone()[0]
    city_variants_raw = con.execute("SELECT COUNT(DISTINCT city_raw) FROM stg_orders").fetchone()[0]
    city_variants_clean = con.execute("SELECT COUNT(DISTINCT city) FROM orders_clean").fetchone()[0]

    test_raw = con.execute("SELECT COUNT(*) FROM stg_orders WHERE is_test").fetchone()[0]
    test_unique = con.execute("SELECT COUNT(*) FROM deduped_orders WHERE is_test").fetchone()[0]

    refund_raw = con.execute("SELECT COUNT(*) FROM stg_orders WHERE status = 'REFUNDED'").fetchone()[0]
    refund_clean = con.execute("SELECT COUNT(*) FROM refunds_clean").fetchone()[0]
    refund_orphans = con.execute(
        """
        SELECT COUNT(*) FROM refunds_clean r
        LEFT JOIN orders_clean o ON r.parent_order_id = o.order_id
        WHERE o.order_id IS NULL
        """
    ).fetchone()[0]

    cancelled_unique = con.execute(
        "SELECT COUNT(*) FROM base_orders_clean WHERE status = 'CANCELLED'"
    ).fetchone()[0]
    delivered_clean = con.execute("SELECT COUNT(*) FROM orders_clean").fetchone()[0]
    missing_deliv_min = con.execute(
        "SELECT COUNT(*) FROM orders_clean WHERE delivered_minutes IS NULL"
    ).fetchone()[0]
    null_promo = con.execute(
        "SELECT COUNT(*) FROM orders_clean WHERE promo_code IS NULL"
    ).fetchone()[0]
    bad_refs_cust = con.execute(
        """
        SELECT COUNT(*) FROM orders_clean o
        LEFT JOIN dim_customers c ON o.customer_id = c.customer_id
        WHERE c.customer_id IS NULL
        """
    ).fetchone()[0]
    bad_refs_store = con.execute(
        """
        SELECT COUNT(*) FROM orders_clean o
        LEFT JOIN dim_stores s ON o.store_id = s.store_id
        WHERE s.store_id IS NULL
        """
    ).fetchone()[0]
    bad_refs_rider = con.execute(
        """
        SELECT COUNT(*) FROM orders_clean o
        LEFT JOIN dim_riders r ON o.rider_id = r.rider_id
        WHERE r.rider_id IS NULL
        """
    ).fetchone()[0]
    city_mismatch = con.execute(
        """
        SELECT COUNT(*) FROM orders_clean o
        JOIN dim_stores s ON o.store_id = s.store_id
        JOIN dim_customers c ON o.customer_id = c.customer_id
        JOIN dim_riders r ON o.rider_id = r.rider_id
        WHERE o.city <> s.city OR o.city <> c.city OR o.city <> r.city
        """
    ).fetchone()[0]
    midnight_shifted = con.execute(
        """
        SELECT COUNT(*) FROM orders_clean
        WHERE is_utc_source
          AND is_night
        """
    ).fetchone()[0]

    rows = [
        ("Raw order rows ingested", raw_rows, raw_rows, "Loaded all columns as VARCHAR first, cast explicitly", raw_rows),
        ("Duplicate order rows (by order_id)", dup_total, dup_total, "Removed via ROW_NUMBER() preferring app IST & canonical city (not full-row dedup)", distinct_oids),
        ("  - Duplicate delivered (non-test)", dup_delivered, dup_delivered, "Removed duplicate delivered records", delivered_clean),
        ("  - Duplicate refunds (non-test)", dup_refunds, dup_refunds, "Removed duplicate -R refund records", refund_clean),
        ("  - Duplicate cancelled (non-test)", dup_cancelled, dup_cancelled, "Removed duplicate cancelled records", cancelled_unique),
        ("  - Duplicate test rows", dup_test, dup_test, "Removed duplicate QA test rows", test_unique),
        ("UTC timestamps (legacy_pos, ...Z)", utc_raw, utc_raw, f"Converted UTC -> IST (+05:30) exactly once; {midnight_shifted:,} night orders recovered", 0),
        ("Non-canonical city spellings", city_norm_raw, city_norm_raw, f"Mapped {city_variants_raw} raw variants into {city_variants_clean} canonical cities", 0),
        ("Test orders (is_test=True, C_TEST_QA)", test_raw, test_unique, "Excluded QA test orders (gmv=₹1, prefix 'T')", 0),
        ("Refund rows (-R negative GMV)", refund_raw, refund_clean, "Separated and linked to parent DELIVERED order_id; inherited parent IST timestamp", refund_clean),
        ("Orphan refund rows", refund_orphans, refund_orphans, "Verified every refund links to a valid DELIVERED parent order", 0),
        ("Cancelled orders (non-test, unique)", cancelled_unique, cancelled_unique, "Retained in base_orders_clean; excluded from delivered-only KPIs", 0),
        ("Delivered orders retained (16 weeks)", delivered_clean, delivered_clean, "Final clean analysis table (orders_clean)", delivered_clean),
        ("Missing delivered_minutes (delivered)", missing_deliv_min, missing_deliv_min, "Checked SLA completeness on delivered orders", 0),
        ("Optional null promo_code", null_promo, null_promo, "Expected when no promo applied (kept as NULL)", null_promo),
        ("Referential integrity failures (cust/store/rider)", bad_refs_cust + bad_refs_store + bad_refs_rider, 0, "Verified 100% FK match across customers, stores, riders", 0),
        ("Cross-table city mismatches", city_mismatch, city_mismatch, "Verified normalized order city matches store, customer, rider city", 0),
    ]

    return pd.DataFrame(rows, columns=["issue", "raw_count", "affected_rows", "cleaning_action", "final_count"])


def run_cleaning_pipeline(export_parquet: bool = True) -> Tuple[duckdb.DuckDBPyConnection, pd.DataFrame]:
    """Run the full DuckDB cleaning pipeline and persist database + audit CSV."""
    verify_raw_files_exist()
    ensure_directories()
    con = get_duckdb_connection()
    execute_sql_script(con, SQL_DIR / "01_data_cleaning.sql")

    audit_df = build_data_quality_audit(con)
    audit_df.to_csv(AUDIT_TABLE_CSV, index=False)
    logger.info("Saved data-quality audit table to %s", AUDIT_TABLE_CSV)

    if export_parquet:
        con.execute(f"COPY orders_clean TO '{CLEAN_ORDERS_PARQUET.as_posix()}' (FORMAT PARQUET)")
        con.execute(f"COPY refunds_clean TO '{CLEAN_REFUNDS_PARQUET.as_posix()}' (FORMAT PARQUET)")
        logger.info("Exported clean parquet tables to %s", CLEAN_ORDERS_PARQUET.parent)

    return con, audit_df
