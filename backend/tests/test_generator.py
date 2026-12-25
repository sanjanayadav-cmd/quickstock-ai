"""Unit tests for the QuickStock AI synthetic data generator."""

from __future__ import annotations

import numpy as np

from ml.catalog import CATEGORY_TO_IDX, ITEMS, STORES
from ml.generate_data import generate_synthetic_sales


def test_catalog_dimensions() -> None:
    assert len(STORES) == 10
    assert len(ITEMS) == 60
    assert len({s.store_id for s in STORES}) == 10
    assert len({i.item_id for i in ITEMS}) == 60


def test_generator_shape_and_non_negative() -> None:
    df = generate_synthetic_sales(
        start_date="2026-10-01",
        end_date="2026-10-07 23:00:00",
        seed=42,
        n_stores=2,
        n_items=10,
    )
    expected_rows = 2 * 10 * 7 * 24
    assert len(df) == expected_rows
    assert (df["units_sold"] >= 0).all()
    assert not df.isna().any().any()


def test_generator_is_deterministic() -> None:
    df1 = generate_synthetic_sales(
        start_date="2026-11-01",
        end_date="2026-11-03 23:00:00",
        seed=123,
        n_stores=1,
        n_items=5,
    )
    df2 = generate_synthetic_sales(
        start_date="2026-11-01",
        end_date="2026-11-03 23:00:00",
        seed=123,
        n_stores=1,
        n_items=5,
    )
    assert np.array_equal(df1["units_sold"].to_numpy(), df2["units_sold"].to_numpy())


def test_diwali_lifts_sweets_more_than_dairy_and_dips_instant_food() -> None:
    df = generate_synthetic_sales(
        start_date="2026-10-25",
        end_date="2026-11-10 23:00:00",
        seed=42,
        n_stores=4,
        n_items=60,
    )
    sweets_idx = CATEGORY_TO_IDX["sweets"]
    dairy_idx = CATEGORY_TO_IDX["dairy"]
    instant_idx = CATEGORY_TO_IDX["instant_food"]

    diwali_day = df[df["timestamp"].dt.strftime("%Y-%m-%d") == "2026-11-08"]
    normal_days = df[df["is_festival"] == 0]

    sweets_ratio = (
        diwali_day[diwali_day["category_idx"] == sweets_idx]["units_sold"].mean()
        / normal_days[normal_days["category_idx"] == sweets_idx]["units_sold"].mean()
    )
    dairy_ratio = (
        diwali_day[diwali_day["category_idx"] == dairy_idx]["units_sold"].mean()
        / normal_days[normal_days["category_idx"] == dairy_idx]["units_sold"].mean()
    )
    instant_ratio = (
        diwali_day[diwali_day["category_idx"] == instant_idx]["units_sold"].mean()
        / normal_days[normal_days["category_idx"] == instant_idx]["units_sold"].mean()
    )

    assert sweets_ratio > 1.45, f"Expected strong Diwali lift for sweets, got {sweets_ratio:.2f}"
    assert sweets_ratio > dairy_ratio, "Sweets should surge more than milk/dairy on Diwali"
    assert instant_ratio < 0.98, f"Expected slight dip for instant food on Diwali, got {instant_ratio:.2f}"


def test_kirana_closed_hours_have_zero_sales() -> None:
    df = generate_synthetic_sales(
        start_date="2026-12-01",
        end_date="2026-12-05 23:00:00",
        seed=42,
        n_stores=2,  # STR01 is kirana (6-23), STR02 is dark store (0-24)
        n_items=5,
    )
    kirana_overnight = df[(df["store_idx"] == 0) & (df["hour"] < 6)]
    dark_overnight = df[(df["store_idx"] == 1) & (df["hour"] < 6)]
    assert (kirana_overnight["units_sold"] == 0).all()
    assert dark_overnight["units_sold"].sum() > 0
