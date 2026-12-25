"""Vectorized synthetic hourly demand generator for QuickStock AI.

Generates: 10 stores × 60 items × hourly sales for 18 months (548 days = 13,152 hours).
Models weekday/weekend, hour-of-day curves, curated Indian festivals with item/category-
specific lifts (including negative lifts for some items), monsoon rain, salary days,
promotions, perishability effects, temperature, and realistic Poisson/negative-binomial noise.

All generated data is SYNTHETIC and deterministically reproducible via seed=42.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ml.catalog import CATEGORIES, CATEGORY_TO_IDX, ITEMS, STORES

BACKEND_DIR = Path(__file__).resolve().parents[1]
FESTIVALS_PATH = BACKEND_DIR / "data" / "festivals.json"
DEFAULT_OUTPUT_PATH = BACKEND_DIR / "data" / "raw" / "sales_hourly.parquet"

# Default 18-month range ending 2026-12-24 (includes Diwali 2025 in train & Diwali 2026 in test)
DEFAULT_START_DATE = "2025-06-25"
DEFAULT_END_DATE = "2026-12-24 23:00:00"

# Normalized hourly shape curves (length 24)
_HOURLY_PROFILES: dict[str, np.ndarray] = {
    "morning_peak": np.array(
        [0.10, 0.06, 0.05, 0.05, 0.08, 0.25, 0.95, 1.55, 1.75, 1.45, 1.05, 0.85,
         0.75, 0.70, 0.72, 0.80, 1.00, 1.25, 1.30, 1.15, 0.90, 0.55, 0.30, 0.16],
        dtype=np.float32,
    ),
    "evening_peak": np.array(
        [0.14, 0.08, 0.05, 0.04, 0.05, 0.12, 0.30, 0.50, 0.65, 0.75, 0.85, 0.95,
         1.05, 1.00, 1.05, 1.25, 1.55, 1.85, 2.05, 1.95, 1.65, 1.15, 0.65, 0.30],
        dtype=np.float32,
    ),
    "dual_peak": np.array(
        [0.08, 0.05, 0.04, 0.04, 0.06, 0.18, 0.65, 1.20, 1.40, 1.25, 1.05, 0.95,
         0.90, 0.80, 0.85, 1.00, 1.25, 1.55, 1.70, 1.50, 1.15, 0.70, 0.35, 0.16],
        dtype=np.float32,
    ),
    "afternoon_peak": np.array(
        [0.12, 0.07, 0.05, 0.04, 0.04, 0.10, 0.25, 0.45, 0.65, 0.85, 1.15, 1.45,
         1.70, 1.80, 1.75, 1.60, 1.45, 1.35, 1.30, 1.15, 0.90, 0.60, 0.35, 0.18],
        dtype=np.float32,
    ),
    "all_day": np.array(
        [0.12, 0.07, 0.05, 0.05, 0.06, 0.15, 0.45, 0.75, 0.95, 1.15, 1.30, 1.35,
         1.25, 1.20, 1.25, 1.30, 1.35, 1.45, 1.50, 1.35, 1.05, 0.70, 0.35, 0.18],
        dtype=np.float32,
    ),
}
for k, arr in _HOURLY_PROFILES.items():
    _HOURLY_PROFILES[k] = arr / arr.mean()


def load_festivals(path: Path = FESTIVALS_PATH) -> list[dict[str, Any]]:
    """Load the curated Indian festival calendar JSON."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)["festivals"]


def _build_festival_matrices(
    dates: pd.DatetimeIndex,
    festivals: list[dict[str, Any]],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str]]:
    """Return daily arrays:
    - is_festival: (n_days,) int8
    - intensity: (n_days,) float32
    - cat_lift: (n_days, n_categories) float32 multiplier (1.0 on non-festival days)
    - festival_names: list[str] length n_days
    """
    n_days = len(dates)
    n_cats = len(CATEGORIES)
    is_fest = np.zeros(n_days, dtype=np.int8)
    intensity = np.zeros(n_days, dtype=np.float32)
    cat_lift = np.ones((n_days, n_cats), dtype=np.float32)
    names = [""] * n_days

    date_to_idx = {d.normalize(): i for i, d in enumerate(dates)}

    for fest in festivals:
        f_date = pd.Timestamp(fest["date"]).normalize()
        w_before = int(fest.get("window_before_days", 1))
        w_after = int(fest.get("window_after_days", 0))
        base_int = float(fest.get("intensity", 0.8))
        lifts = fest.get("category_lifts", {})

        for offset in range(-w_before, w_after + 1):
            d = f_date + pd.Timedelta(days=offset)
            idx = date_to_idx.get(d)
            if idx is None:
                continue
            # Peak on the festival day and day before, tapering across window
            if offset == 0:
                decay = 1.0
            elif offset < 0:
                decay = max(0.35, 1.0 - 0.14 * abs(offset))
            else:
                decay = max(0.30, 1.0 - 0.35 * offset)

            eff_int = base_int * decay
            is_fest[idx] = 1
            if eff_int > intensity[idx]:
                intensity[idx] = eff_int
                names[idx] = fest["name"]

            for cat_name, mult in lifts.items():
                ci = CATEGORY_TO_IDX.get(cat_name)
                if ci is None:
                    continue
                blended = 1.0 + (float(mult) - 1.0) * decay
                # Compose if overlapping festivals (take stronger deviation from 1.0)
                if abs(blended - 1.0) > abs(cat_lift[idx, ci] - 1.0):
                    cat_lift[idx, ci] = blended

    return is_fest, intensity, cat_lift, names


def _generate_city_weather(
    timestamps: pd.DatetimeIndex,
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate realistic Indian city hourly weather (rain_mm, is_rain, temp_c).

    Returns arrays of shape (n_stores, n_hours).
    """
    n_stores = len(STORES)
    n_hours = len(timestamps)
    months = timestamps.month.to_numpy()
    hours = timestamps.hour.to_numpy()

    rain_mm = np.zeros((n_stores, n_hours), dtype=np.float32)
    temp_c = np.zeros((n_stores, n_hours), dtype=np.float32)

    # Seasonal monsoon rain probabilities & base temps by region
    region_temp_base = {"south": 27.5, "south_west": 28.5, "west": 28.0, "north": 25.5}
    region_temp_amp = {"south": 4.0, "south_west": 6.5, "west": 5.0, "north": 12.5}
    region_monsoon_boost = {"south": 0.22, "south_west": 0.24, "west": 0.34, "north": 0.20}

    month_rain_curve = np.array(
        [0.03, 0.03, 0.04, 0.06, 0.12, 0.45, 0.65, 0.60, 0.42, 0.24, 0.10, 0.04],
        dtype=np.float32,
    )
    # Diurnal temperature wave: coolest at 05:00, warmest at 14:00
    diurnal = np.sin(2.0 * np.pi * (hours - 8) / 24.0).astype(np.float32) * 4.2
    # Annual temperature wave: warmest in May, coolest in Jan
    annual = np.sin(2.0 * np.pi * (months - 2.5) / 12.0).astype(np.float32)

    for s_idx, store in enumerate(STORES):
        reg = store.region
        # Correlated rain storm episodes via smoothed daily-scale bursts
        n_days = (n_hours + 23) // 24
        day_months = timestamps[::24].month.to_numpy()[:n_days]
        day_prob = np.clip(month_rain_curve[day_months - 1] * (region_monsoon_boost[reg] / 0.24), 0.02, 0.72)
        rainy_days = rng.random(n_days) < day_prob
        day_rain_flag = np.repeat(rainy_days, 24)[:n_hours]

        # Within a rainy day, rain falls in sporadic hours (~35% chance)
        hour_rain_flag = day_rain_flag & (rng.random(n_hours) < 0.38)
        intensities = rng.gamma(shape=1.8, scale=4.2, size=n_hours).astype(np.float32)
        r = np.where(hour_rain_flag, np.clip(intensities, 0.4, 48.0), 0.0).astype(np.float32)
        rain_mm[s_idx] = r

        base_t = region_temp_base[reg] + region_temp_amp[reg] * annual + diurnal
        cool_when_rain = np.where(r > 0, -2.5, 0.0).astype(np.float32)
        noise_t = rng.normal(0.0, 1.1, size=n_hours).astype(np.float32)
        temp_c[s_idx] = np.clip(base_t + cool_when_rain + noise_t, 8.0, 44.0)

    is_rain = (rain_mm >= 0.5).astype(np.int8)
    return rain_mm, is_rain, temp_c


def generate_synthetic_sales(
    start_date: str = DEFAULT_START_DATE,
    end_date: str = DEFAULT_END_DATE,
    seed: int = 42,
    n_stores: int | None = None,
    n_items: int | None = None,
) -> pd.DataFrame:
    """Generate the full hourly synthetic retail sales dataset.

    Defaults to all 10 stores × 60 items × 18 months (7,891,200 rows).
    Optional n_stores/n_items limits support fast unit tests.
    """
    rng = np.random.default_rng(seed)
    stores = STORES[:n_stores] if n_stores is not None else STORES
    items = ITEMS[:n_items] if n_items is not None else ITEMS
    s_count = len(stores)
    i_count = len(items)

    timestamps = pd.date_range(start=start_date, end=end_date, freq="h")
    n_hours = len(timestamps)
    daily_dates = pd.date_range(start=timestamps[0].normalize(), end=timestamps[-1].normalize(), freq="D")

    festivals = load_festivals()
    d_is_fest, d_fest_int, d_cat_lift, _ = _build_festival_matrices(daily_dates, festivals)

    # Map each hourly timestamp to its daily index
    day_offsets = ((timestamps.normalize() - daily_dates[0]).days).to_numpy()
    h_is_fest = d_is_fest[day_offsets]
    h_fest_int = d_fest_int[day_offsets]
    h_cat_lift = d_cat_lift[day_offsets]  # (n_hours, n_cats)

    hours = timestamps.hour.to_numpy()
    dows = timestamps.day_of_week.to_numpy()
    doms = timestamps.day.to_numpy()
    months = timestamps.month.to_numpy()

    is_weekend = (dows >= 5).astype(np.int8)
    is_salary_day = ((doms <= 5) | (doms >= 28)).astype(np.int8)

    # Weather (subsetted for stores)
    full_rain_mm, full_is_rain, full_temp_c = _generate_city_weather(timestamps, rng)
    rain_mm = full_rain_mm[:s_count]
    is_rain = full_is_rain[:s_count]
    temp_c = full_temp_c[:s_count]

    # Precompute item static arrays
    item_cat_idx = np.array([CATEGORY_TO_IDX[it.category] for it in items], dtype=np.int8)
    item_base = np.array([it.base_hourly_demand for it in items], dtype=np.float32)
    item_rain_el = np.array([it.rain_elasticity for it in items], dtype=np.float32)
    item_sal_lift = np.array([it.salary_day_lift for it in items], dtype=np.float32)
    item_wknd_lift = np.array([it.weekend_lift for it in items], dtype=np.float32)
    item_promo_lift = np.array([it.promo_lift for it in items], dtype=np.float32)
    item_fest_sens = np.array([it.festival_sensitivity for it in items], dtype=np.float32)
    item_perish = np.array([it.perishability_score for it in items], dtype=np.float32)
    item_price = np.array([it.price_inr for it in items], dtype=np.float32)
    item_hour_curves = np.stack([_HOURLY_PROFILES[it.hourly_profile][hours] for it in items], axis=0)  # (I, H)

    # Slight seasonal drift & gradual organic growth (+8% over 18 months)
    trend = np.linspace(0.96, 1.04, n_hours, dtype=np.float32)
    # Summer heat lifts beverages & ice cream
    summer_factor = np.clip((temp_c - 26.0) / 14.0, -0.4, 0.8)  # (S, H)

    # Build store-by-store chunks to keep peak memory lean
    chunks: list[pd.DataFrame] = []
    n_days = len(daily_dates)

    for s_pos, store in enumerate(stores):
        s_scale = np.float32(store.demand_scale)
        is_dark = np.int8(1 if store.store_type == "dark_store" else 0)
        open_mask = ((hours >= store.open_hour) & (hours < store.close_hour)).astype(np.float32)
        if store.store_type == "kirana":
            # Very tiny chance of stray early/late sale vs closed shutter
            open_mask = np.where(open_mask > 0, 1.0, 0.0).astype(np.float32)

        # Store-specific small item affinity tweak (deterministic per store+item)
        item_affinity = rng.uniform(0.86, 1.16, size=i_count).astype(np.float32)

        # Daily promotion schedule per item (~7% of item-days on promo)
        daily_promo = (rng.random((i_count, n_days)) < 0.07).astype(np.int8)
        promo_mat = daily_promo[:, day_offsets]  # (I, H)

        # Base expected demand λ matrix of shape (I, H)
        lam = (item_base * s_scale * item_affinity)[:, None] * item_hour_curves
        lam *= open_mask[None, :]
        lam *= trend[None, :]

        # Weekend lift
        wknd_mult = np.where(is_weekend[None, :] == 1, item_wknd_lift[:, None], 1.0).astype(np.float32)
        lam *= wknd_mult

        # Salary day lift
        sal_mult = np.where(is_salary_day[None, :] == 1, 1.0 + item_sal_lift[:, None], 1.0).astype(np.float32)
        lam *= sal_mult

        # Festival lift (item-specific sensitivity on top of category multiplier)
        cat_lift_ih = h_cat_lift[:, item_cat_idx].T  # (I, H)
        fest_mult = np.maximum(0.4, 1.0 + (cat_lift_ih - 1.0) * item_fest_sens[:, None]).astype(np.float32)
        lam *= fest_mult

        # Rain elasticity (scaled by rain intensity, capped)
        rain_intensity = np.clip(rain_mm[s_pos] / 12.0, 0.0, 1.4)[None, :]  # (1, H)
        rain_mult = np.maximum(0.35, 1.0 + item_rain_el[:, None] * rain_intensity).astype(np.float32)
        lam *= rain_mult

        # Temperature effect for cold drinks & ice cream
        is_cold_cat = ((item_cat_idx == CATEGORY_TO_IDX["ice_cream"]) | (item_cat_idx == CATEGORY_TO_IDX["beverages"])).astype(np.float32)
        temp_mult = np.maximum(0.65, 1.0 + 0.30 * is_cold_cat[:, None] * summer_factor[s_pos][None, :]).astype(np.float32)
        lam *= temp_mult

        # Promotions
        promo_mult = np.where(promo_mat == 1, item_promo_lift[:, None], 1.0).astype(np.float32)
        lam *= promo_mult

        # Slightly higher late-night dark-store activity
        if is_dark:
            late = ((hours >= 21) | (hours <= 1)).astype(np.float32)
            lam *= (1.0 + 0.25 * late[None, :])

        # Overdispersed realistic count noise (Gamma-Poisson / Negative Binomial)
        lam = np.clip(lam, 0.0, 120.0)
        # Apply Gamma dispersion only where lam > 0
        gamma_noise = rng.gamma(shape=14.0, scale=1.0 / 14.0, size=lam.shape).astype(np.float32)
        noisy_lam = lam * gamma_noise
        units = rng.poisson(noisy_lam).astype(np.float32)
        # Exact zero when kirana shutter is closed
        units *= open_mask[None, :]

        # Flatten in (item_idx, hour) order so lag shifting per (store, item) is contiguous
        total_rows = i_count * n_hours
        chunk = pd.DataFrame(
            {
                "timestamp": np.tile(timestamps.to_numpy(), i_count),
                "store_idx": np.full(total_rows, store.store_idx, dtype=np.int8),
                "item_idx": np.repeat(np.array([it.item_idx for it in items], dtype=np.int16), n_hours),
                "category_idx": np.repeat(item_cat_idx, n_hours),
                "is_dark_store": np.full(total_rows, is_dark, dtype=np.int8),
                "hour": np.tile(hours.astype(np.int8), i_count),
                "day_of_week": np.tile(dows.astype(np.int8), i_count),
                "is_weekend": np.tile(is_weekend, i_count),
                "day_of_month": np.tile(doms.astype(np.int8), i_count),
                "month": np.tile(months.astype(np.int8), i_count),
                "is_salary_day": np.tile(is_salary_day, i_count),
                "is_festival": np.tile(h_is_fest, i_count),
                "festival_intensity": np.tile(h_fest_int, i_count),
                "festival_category_lift": cat_lift_ih.ravel(),
                "rain_mm": np.tile(rain_mm[s_pos], i_count),
                "is_rain": np.tile(is_rain[s_pos], i_count),
                "temperature_c": np.tile(temp_c[s_pos], i_count),
                "is_promo": promo_mat.ravel(),
                "perishability_score": np.repeat(item_perish, n_hours),
                "price_inr": np.repeat(item_price, n_hours),
                "units_sold": units.ravel(),
            }
        )
        chunks.append(chunk)

    df = pd.concat(chunks, ignore_index=True)
    return df


def main() -> None:
    DEFAULT_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    print(f"Generating synthetic hourly sales ({len(STORES)} stores x {len(ITEMS)} items x 18 months)...")
    df = generate_synthetic_sales()
    df.to_parquet(DEFAULT_OUTPUT_PATH, index=False, compression="snappy")
    size_mb = DEFAULT_OUTPUT_PATH.stat().st_size / (1024 * 1024)
    print(f"Saved {len(df):,} rows to {DEFAULT_OUTPUT_PATH} ({size_mb:.2f} MB)")
    print(f"Date range: {df['timestamp'].min()} -> {df['timestamp'].max()}")
    print(f"Total units sold: {df['units_sold'].sum():,.0f}")


if __name__ == "__main__":
    main()
