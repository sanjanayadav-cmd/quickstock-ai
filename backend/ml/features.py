"""Shared leak-free feature engineering for training and online inference."""

from __future__ import annotations

import numpy as np
import pandas as pd

FEATURE_COLUMNS: list[str] = [
    "store_idx",
    "item_idx",
    "category_idx",
    "is_dark_store",
    "hour",
    "hour_sin",
    "hour_cos",
    "day_of_week",
    "dow_sin",
    "dow_cos",
    "is_weekend",
    "day_of_month",
    "month",
    "is_salary_day",
    "is_festival",
    "festival_intensity",
    "festival_category_lift",
    "rain_mm",
    "is_rain",
    "temperature_c",
    "is_promo",
    "perishability_score",
    "price_inr",
    "lag_1",
    "lag_24",
    "lag_48",
    "lag_168",
    "rolling_mean_24",
    "rolling_std_24",
    "rolling_mean_168",
]

FEATURE_LABELS: dict[str, str] = {
    "store_idx": "Store location profile",
    "item_idx": "Item baseline demand",
    "category_idx": "Product category trend",
    "is_dark_store": "Dark-store 24/7 format",
    "hour": "Hour of day",
    "hour_sin": "Time-of-day rhythm",
    "hour_cos": "Time-of-day rhythm",
    "day_of_week": "Day of week",
    "dow_sin": "Weekly shopping cycle",
    "dow_cos": "Weekly shopping cycle",
    "is_weekend": "Weekend traffic",
    "day_of_month": "Day of month",
    "month": "Seasonal month effect",
    "is_salary_day": "Salary-week spending boost",
    "is_festival": "Festival day window",
    "festival_intensity": "Festival strength",
    "festival_category_lift": "Festival lift for this category",
    "rain_mm": "Rainfall intensity",
    "is_rain": "Rainy weather",
    "temperature_c": "Temperature",
    "is_promo": "Active promotion / discount",
    "perishability_score": "Shelf-life perishability",
    "price_inr": "Item price point",
    "lag_1": "Previous hour's sales",
    "lag_24": "Same hour yesterday",
    "lag_48": "Same hour 2 days ago",
    "lag_168": "Same hour last week",
    "rolling_mean_24": "Last 24h average sales",
    "rolling_std_24": "Last 24h demand volatility",
    "rolling_mean_168": "Last 7-day average sales",
}


def add_calendar_cyclical_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add cyclical sin/cos encodings for hour of day and day of week."""
    out = df.copy()
    hour = out["hour"].astype(np.float32)
    dow = out["day_of_week"].astype(np.float32)
    out["hour_sin"] = np.sin(2.0 * np.pi * hour / 24.0).astype(np.float32)
    out["hour_cos"] = np.cos(2.0 * np.pi * hour / 24.0).astype(np.float32)
    out["dow_sin"] = np.sin(2.0 * np.pi * dow / 7.0).astype(np.float32)
    out["dow_cos"] = np.cos(2.0 * np.pi * dow / 7.0).astype(np.float32)
    return out


def build_lag_features_grouped(
    df: pd.DataFrame,
    target_col: str = "units_sold",
    sort: bool = True,
) -> pd.DataFrame:
    """Compute strictly backward-looking lags and rolling stats per (store_idx, item_idx).

    All rolling windows are shifted by 1 hour so no future information leaks into the row.
    """
    if sort:
        df = df.sort_values(["store_idx", "item_idx", "timestamp"], kind="mergesort").reset_index(drop=True)

    grp = df.groupby(["store_idx", "item_idx"], sort=False)[target_col]
    lag_1 = grp.shift(1)
    df["lag_1"] = lag_1.astype(np.float32)
    df["lag_24"] = grp.shift(24).astype(np.float32)
    df["lag_48"] = grp.shift(48).astype(np.float32)
    df["lag_168"] = grp.shift(168).astype(np.float32)

    # Shift before rolling to prevent leaking current hour's actual sales
    shifted = lag_1
    df["rolling_mean_24"] = (
        shifted.groupby([df["store_idx"], df["item_idx"]], sort=False)
        .rolling(window=24, min_periods=1)
        .mean()
        .reset_index(level=[0, 1], drop=True)
        .astype(np.float32)
    )
    df["rolling_std_24"] = (
        shifted.groupby([df["store_idx"], df["item_idx"]], sort=False)
        .rolling(window=24, min_periods=2)
        .std()
        .reset_index(level=[0, 1], drop=True)
        .fillna(0.0)
        .astype(np.float32)
    )
    df["rolling_mean_168"] = (
        shifted.groupby([df["store_idx"], df["item_idx"]], sort=False)
        .rolling(window=168, min_periods=24)
        .mean()
        .reset_index(level=[0, 1], drop=True)
        .astype(np.float32)
    )
    return df


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray, mape_threshold: float = 1.0) -> dict[str, float]:
    """Compute honest forecast accuracy metrics.

    - WAPE: sum(|y - yhat|) / sum(|y|) * 100 (primary metric for hourly retail demand)
    - MAPE: mean(|y - yhat| / y) * 100 evaluated strictly where y >= mape_threshold
    - MAE: mean(|y - yhat|)
    - RMSE: sqrt(mean((y - yhat)^2))
    """
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.maximum(np.asarray(y_pred, dtype=np.float64), 0.0)
    abs_err = np.abs(yt - yp)

    denom = float(np.sum(np.abs(yt)))
    wape = float(np.sum(abs_err) / denom * 100.0) if denom > 0 else 0.0
    mae = float(np.mean(abs_err))
    rmse = float(np.sqrt(np.mean((yt - yp) ** 2)))

    mask = yt >= mape_threshold
    mape = float(np.mean(abs_err[mask] / yt[mask]) * 100.0) if np.any(mask) else 0.0
    return {
        "wape_pct": round(wape, 2),
        "mape_pct": round(mape, 2),
        "mape_n": int(np.sum(mask)),
        "mape_threshold": mape_threshold,
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
    }


def pinball_loss(y_true: np.ndarray, y_pred: np.ndarray, alpha: float) -> float:
    """Compute mean pinball (quantile) loss."""
    diff = np.asarray(y_true, dtype=np.float64) - np.asarray(y_pred, dtype=np.float64)
    return float(np.mean(np.maximum(alpha * diff, (alpha - 1.0) * diff)))
