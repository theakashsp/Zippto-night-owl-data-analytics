"""Tests for data cleaning: duplicates, timestamps, cities, refunds, night/day, SLA."""

from __future__ import annotations

import pandas as pd
import pytest

from src.data_cleaning import (
    classify_night_day,
    clean_orders_dataframe,
    normalize_city,
    parse_timestamp_to_ist,
)


def test_city_normalization() -> None:
    assert normalize_city("BLR") == "Bengaluru"
    assert normalize_city("Bangalore") == "Bengaluru"
    assert normalize_city("bengaluru ") == "Bengaluru"
    assert normalize_city("Bombay") == "Mumbai"
    assert normalize_city("mumbai") == "Mumbai"
    assert normalize_city("Gurgaon") == "Gurugram"
    assert normalize_city("Hyd") == "Hyderabad"
    assert normalize_city("hyderabad") == "Hyderabad"


def test_timestamp_conversion_no_double_shift() -> None:
    # UTC timestamp: 2026-10-29T12:48:20Z -> 2026-10-29 18:18:20 IST
    ist_from_utc = parse_timestamp_to_ist("2026-10-29T12:48:20Z", source_system="legacy_pos")
    assert ist_from_utc == pd.Timestamp("2026-10-29 18:18:20")

    # Midnight boundary: 2026-10-29T19:00:00Z -> 2026-10-30 00:30:00 IST (Night!)
    midnight_ist = parse_timestamp_to_ist("2026-10-29T19:00:00Z", source_system="legacy_pos")
    assert midnight_ist == pd.Timestamp("2026-10-30 00:30:00")
    assert classify_night_day(midnight_ist) == "Night"

    # Already IST: must NOT shift by +5:30!
    already_ist = parse_timestamp_to_ist("2026-10-29 18:18:20", source_system="app")
    assert already_ist == pd.Timestamp("2026-10-29 18:18:20")


def test_night_day_classification_boundaries() -> None:
    assert classify_night_day(pd.Timestamp("2026-10-01 00:00:00")) == "Night"
    assert classify_night_day(pd.Timestamp("2026-10-01 03:59:59")) == "Night"
    assert classify_night_day(pd.Timestamp("2026-10-01 04:00:00")) == "Day"
    assert classify_night_day(pd.Timestamp("2026-10-01 23:59:59")) == "Day"


def test_dedup_refund_linking_and_test_exclusion() -> None:
    raw = pd.DataFrame(
        [
            # Duplicate pair with DIFFERENT city spelling & UTC vs IST source
            {
                "order_id": "O100",
                "customer_id": "C1",
                "store_id": "S1",
                "rider_id": "R1",
                "city": "Bangalore",
                "created_at": "2026-10-01T19:30:00Z",
                "source_system": "legacy_pos",
                "status": "DELIVERED",
                "gmv": 500.0,
                "discount": 0.0,
                "delivery_fee": 25.0,
                "promo_code": None,
                "promised_minutes": 10,
                "delivered_minutes": 9.0,
                "is_test": False,
            },
            {
                "order_id": "O100",
                "customer_id": "C1",
                "store_id": "S1",
                "rider_id": "R1",
                "city": "Bengaluru",
                "created_at": "2026-10-02 01:00:00",
                "source_system": "app",
                "status": "DELIVERED",
                "gmv": 500.0,
                "discount": 0.0,
                "delivery_fee": 25.0,
                "promo_code": None,
                "promised_minutes": 10,
                "delivered_minutes": 9.0,
                "is_test": False,
            },
            # Linked refund (+6 hours later, appears during DAY if not linked!)
            {
                "order_id": "O100-R",
                "customer_id": "C1",
                "store_id": "S1",
                "rider_id": "R1",
                "city": "Bengaluru",
                "created_at": "2026-10-02 07:00:00",
                "source_system": "app",
                "status": "REFUNDED",
                "gmv": -200.0,
                "discount": 0.0,
                "delivery_fee": 0.0,
                "promo_code": None,
                "promised_minutes": 10,
                "delivered_minutes": None,
                "is_test": False,
            },
            # QA test order (must be excluded)
            {
                "order_id": "T999",
                "customer_id": "C_TEST_QA",
                "store_id": "S1",
                "rider_id": "R1",
                "city": "BLR",
                "created_at": "2026-10-02 01:00:00",
                "source_system": "app",
                "status": "DELIVERED",
                "gmv": 1.0,
                "discount": 0.0,
                "delivery_fee": 0.0,
                "promo_code": None,
                "promised_minutes": 10,
                "delivered_minutes": 12.0,
                "is_test": True,
            },
        ]
    )

    delivered, refunds = clean_orders_dataframe(raw)
    assert len(delivered) == 1
    assert len(refunds) == 1
    row = delivered.iloc[0]
    assert row["order_id"] == "O100"
    assert row["city"] == "Bengaluru"
    assert row["source_system"] == "app"
    assert row["period"] == "Night"
    assert row["refunded_gmv"] == pytest.approx(200.0)
    assert row["net_gmv"] == pytest.approx(300.0)
    assert bool(row["is_on_time"]) is True
