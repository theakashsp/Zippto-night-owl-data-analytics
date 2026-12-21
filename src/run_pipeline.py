"""End-to-end orchestrator for the Zippto Night Owl analytics pipeline.

Runs:
  1. SQL data cleaning & normalization -> DuckDB + parquet
  2. Automated data-quality validations
  3. All 12 mandatory business questions (SQL)
  4. Unit economics & store-night utilization (SQL)
  5. Statistical A/B experiment analysis (customer-level)
  6. Bonus A (daytime spillover) & Bonus B (4-week demand forecast)
  7. Exports compact aggregate datasets (agg_*.parquet / summary_metrics.json)
     so the Streamlit Community Cloud dashboard runs fast with zero raw PII.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict

import pandas as pd

# Allow running directly as `python src/run_pipeline.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.bonus_analysis import run_bonus_a_daytime_lift, run_bonus_b_forecast
from src.business_metrics import compute_all_business_questions
from src.config import PROCESSED_DATA_DIR, SUMMARY_METRICS_JSON, ensure_directories
from src.data_cleaning import run_cleaning_pipeline
from src.data_validation import validate_cleaned_database
from src.experiment_analysis import run_full_experiment_analysis
from src.unit_economics import get_unit_economics_tables

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


def _df_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    return json.loads(df.to_json(orient="records", date_format="iso"))


def export_dashboard_aggregates(con) -> None:
    """Export compact, filterable aggregate cubes for Streamlit Cloud deployment."""
    # Main cube: daily x city x hour x period x experiment_group (covers EVERY global filter!)
    cube = con.execute(
        """
        SELECT
            order_date_ist,
            week_num,
            city,
            hour_ist,
            period,
            is_post_launch,
            is_night,
            experiment_group,
            COUNT(*) AS orders,
            COUNT(*) FILTER (WHERE is_on_time) AS on_time_orders,
            COUNT(*) FILTER (WHERE is_refunded) AS refunded_orders,
            SUM(gmv) AS gross_gmv,
            SUM(refunded_gmv) AS refunded_gmv,
            SUM(net_gmv) AS net_gmv,
            SUM(discount) AS discount,
            SUM(delivery_fee) AS delivery_fee,
            SUM(net_revenue) AS net_revenue,
            SUM(net_revenue_pre_refund) AS net_revenue_pre_refund,
            SUM(rider_cost) AS rider_cost,
            SUM(packaging_cost) AS packaging_cost,
            SUM(allocated_night_store_cost) AS night_store_cost,
            SUM(contribution_margin) AS contribution_margin,
            SUM(contribution_margin_pre_refund) AS contribution_margin_pre_refund,
            SUM(contribution_margin_full_refund_writeoff) AS contribution_margin_full_writeoff,
            SUM(delivered_minutes) AS sum_delivered_minutes,
            SUM(promised_minutes) AS sum_promised_minutes
        FROM orders_clean
        GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
        """
    ).fetchdf()
    cube.to_parquet(PROCESSED_DATA_DIR / "agg_orders_cube.parquet", index=False)

    # Experiment customer-level city x week rollup (allows city & week filtering on Experiment page!)
    exp_city = con.execute(
        """
        SELECT
            c.city,
            e.experiment_group,
            COUNT(*) AS assigned_users,
            COUNT(*) FILTER (WHERE COALESCE(n.night_orders, 0) >= 1) AS converted_users,
            SUM(COALESCE(n.night_orders, 0)) AS night_orders,
            SUM(COALESCE(n.night_gmv, 0.0)) AS night_gmv,
            SUM(COALESCE(n.night_cm, 0.0)) AS night_cm
        FROM dim_experiment e
        JOIN dim_customers c ON e.customer_id = c.customer_id
        LEFT JOIN (
            SELECT customer_id, COUNT(*) AS night_orders, SUM(gmv) AS night_gmv, SUM(contribution_margin) AS night_cm
            FROM orders_clean
            WHERE is_post_launch AND is_night
            GROUP BY customer_id
        ) n ON e.customer_id = n.customer_id
        GROUP BY 1, 2
        """
    ).fetchdf()
    exp_city.to_parquet(PROCESSED_DATA_DIR / "agg_experiment_city.parquet", index=False)

    # Experiment weekly x city rollup (post-launch Weeks 9-16)
    exp_weekly_city = con.execute(
        """
        WITH weeks AS (SELECT UNNEST([9,10,11,12,13,14,15,16]) AS week_num),
        gs AS (
            SELECT c.city, e.experiment_group, COUNT(*) AS assigned_users
            FROM dim_experiment e
            JOIN dim_customers c ON e.customer_id = c.customer_id
            GROUP BY 1, 2
        ),
        wo AS (
            SELECT week_num, city, experiment_group,
                   COUNT(*) AS night_orders,
                   COUNT(DISTINCT customer_id) AS converted_users,
                   SUM(gmv) AS night_gmv,
                   SUM(contribution_margin) AS night_cm
            FROM orders_clean
            WHERE is_post_launch AND is_night
            GROUP BY 1, 2, 3
        )
        SELECT
            w.week_num, gs.city, gs.experiment_group, gs.assigned_users,
            COALESCE(wo.night_orders, 0) AS night_orders,
            COALESCE(wo.converted_users, 0) AS converted_users,
            COALESCE(wo.night_gmv, 0.0) AS night_gmv,
            COALESCE(wo.night_cm, 0.0) AS night_cm
        FROM weeks w
        CROSS JOIN gs
        LEFT JOIN wo
            ON w.week_num = wo.week_num AND gs.city = wo.city AND gs.experiment_group = wo.experiment_group
        ORDER BY 1, 2, 3
        """
    ).fetchdf()
    exp_weekly_city.to_parquet(PROCESSED_DATA_DIR / "agg_experiment_weekly_city.parquet", index=False)

    # Store-night spine aggregate
    spine = con.execute("SELECT * FROM night_store_spine").fetchdf()
    spine.to_parquet(PROCESSED_DATA_DIR / "agg_store_nights.parquet", index=False)

    logger.info(
        "Exported dashboard aggregates: cube=%d rows, exp_city=%d rows, exp_weekly_city=%d rows, spine=%d rows",
        len(cube), len(exp_city), len(exp_weekly_city), len(spine),
    )


def main() -> Dict[str, Any]:
    ensure_directories()
    logger.info("Starting Zippto Night Owl pipeline...")

    con, audit_df = run_cleaning_pipeline(export_parquet=True)
    validations = validate_cleaned_database(con)
    failed = [v for v in validations if not v.passed]
    for v in validations:
        status = "PASS" if v.passed else "FAIL"
        logger.info("[VALIDATION %s] %s: %s", status, v.name, v.detail)
    if failed:
        raise RuntimeError(f"{len(failed)} validation checks failed: {[v.name for v in failed]}")

    bq = compute_all_business_questions(con)
    ue = get_unit_economics_tables(con)
    exp = run_full_experiment_analysis(con)
    bonus_a = run_bonus_a_daytime_lift(con)
    bonus_b = run_bonus_b_forecast(con)

    export_dashboard_aggregates(con)

    # Export key CSVs for reports & dashboard convenience
    ue["hourly"].to_csv(PROCESSED_DATA_DIR / "agg_hourly_ue.csv", index=False)
    ue["city_night"].to_csv(PROCESSED_DATA_DIR / "agg_city_night_ue.csv", index=False)
    ue["store_utilization"].to_csv(PROCESSED_DATA_DIR / "agg_store_utilization.csv", index=False)
    exp["balance"].to_csv(PROCESSED_DATA_DIR / "agg_experiment_balance.csv", index=False)
    exp["metrics"].to_csv(PROCESSED_DATA_DIR / "agg_experiment_metrics.csv", index=False)
    exp["weekly_novelty"].to_csv(PROCESSED_DATA_DIR / "agg_experiment_weekly_novelty.csv", index=False)
    bonus_a["summary"].to_csv(PROCESSED_DATA_DIR / "agg_bonus_a_daytime.csv", index=False)
    bonus_b["history"].to_csv(PROCESSED_DATA_DIR / "agg_bonus_b_history.csv", index=False)
    bonus_b["forecast"].to_csv(PROCESSED_DATA_DIR / "agg_bonus_b_forecast.csv", index=False)

    # Save structured summary JSON
    summary: Dict[str, Any] = {
        "validations": [{"name": v.name, "passed": v.passed, "detail": v.detail} for v in validations],
        "audit": _df_records(audit_df),
        "business_questions": {
            "q1_delivered_orders": bq["q1_delivered_orders"],
            "q2_net_gmv_by_city": _df_records(bq["q2_net_gmv_by_city"]),
            "q3_night_share": bq["q3_night_share"],
            "q4_aov": _df_records(bq["q4_aov"]),
            "q5_on_time": _df_records(bq["q5_on_time"]),
            "q6_cm_per_order": _df_records(bq["q6_cm_per_order"]),
            "q7_city_night_cm": _df_records(bq["q7_city_night_cm"]),
            "q8_night_repeat_rate": bq["q8_night_repeat_rate"],
            "q9_refund_rate": _df_records(bq["q9_refund_rate"]),
            "q10_duplicates_removed": bq["q10_duplicates_removed"],
            "q11_utc_raw_rows": bq["q11_utc_raw_rows"],
            "q12_experiment": _df_records(bq["q12_experiment"]),
        },
        "unit_economics": {
            "night_day_pnl": _df_records(ue["night_day_pnl"]),
            "hourly": _df_records(ue["hourly"]),
            "city_night": _df_records(ue["city_night"]),
            "store_utilization": _df_records(ue["store_utilization"]),
            "breakeven": _df_records(ue["breakeven"]),
        },
        "experiment": {
            "user_counts": exp["user_counts"],
            "balance": _df_records(exp["balance"]),
            "city_balance": _df_records(exp["city_balance"]),
            "metrics": _df_records(exp["metrics"]),
            "weekly_novelty": _df_records(exp["weekly_novelty"]),
            "novelty_trend": exp["novelty_trend"],
        },
        "bonus_a": {
            "summary": _df_records(bonus_a["summary"]),
            "day_orders_diff": bonus_a["day_orders_diff"],
            "day_orders_p_value": bonus_a["day_orders_p_value"],
            "pre_orders_diff": bonus_a["pre_orders_diff"],
            "pre_orders_p_value": bonus_a["pre_orders_p_value"],
            "did_diff": bonus_a["did_diff"],
            "did_p_value": bonus_a["did_p_value"],
            "exp_day_orders_treat": bonus_a["exp_day_orders_treat"],
            "exp_day_orders_ctrl": bonus_a["exp_day_orders_ctrl"],
            "exp_day_orders_p_value": bonus_a["exp_day_orders_p_value"],
        },
        "bonus_b": {
            "metrics": bonus_b["metrics"],
        },
    }
    SUMMARY_METRICS_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    logger.info("Saved summary metrics to %s", SUMMARY_METRICS_JSON)
    con.close()
    return summary


if __name__ == "__main__":
    main()
