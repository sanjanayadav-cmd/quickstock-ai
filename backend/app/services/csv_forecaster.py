"""CSV upload with automatic column mapping and immediate forecasting on user data."""

from __future__ import annotations

import io
from typing import Any

import numpy as np
import pandas as pd

_COLUMN_ALIASES: dict[str, list[str]] = {
    "date": ["date", "timestamp", "datetime", "day", "order_date", "sale_date", "ds", "time", "week"],
    "sales": ["sales", "units", "units_sold", "qty", "quantity", "demand", "sold", "y", "volume", "orders", "count"],
    "item": ["item", "item_name", "sku", "product", "product_name", "item_id", "article", "name"],
    "store": ["store", "store_id", "store_name", "branch", "shop", "location", "outlet"],
    "price": ["price", "mrp", "unit_price", "price_inr", "rate"],
}


def auto_map_columns(columns: list[str]) -> dict[str, str | None]:
    """Heuristically map arbitrary user CSV headers to canonical QuickStock fields."""
    norm_map = {c.strip().lower().replace(" ", "_").replace("-", "_"): c for c in columns}
    result: dict[str, str | None] = {k: None for k in _COLUMN_ALIASES}

    for canonical, aliases in _COLUMN_ALIASES.items():
        # Exact match first
        for alias in aliases:
            if alias in norm_map:
                result[canonical] = norm_map[alias]
                break
        if result[canonical] is not None:
            continue
        # Substring fallback
        for norm_col, orig_col in norm_map.items():
            if any(alias in norm_col for alias in aliases):
                if orig_col not in result.values():
                    result[canonical] = orig_col
                    break
    return result


def forecast_from_csv_bytes(
    raw_bytes: bytes,
    filename: str = "upload.csv",
    horizon_days: int = 7,
) -> dict[str, Any]:
    """Parse an uploaded CSV, auto-map columns, validate, and produce a range forecast per item.

    Uses a lightweight seasonal exponential-smoothing + weekday profile forecaster so it works
    immediately on any user dataset regardless of whether it matches our 60 synthetic SKUs.
    """
    if len(raw_bytes) == 0:
        raise ValueError("Uploaded CSV file is empty.")
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise ValueError("CSV file exceeds the 5 MB limit.")

    try:
        df = pd.read_csv(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise ValueError(f"Could not parse CSV: {exc}") from exc

    if df.empty:
        raise ValueError("CSV contains headers but zero data rows.")

    mapping = auto_map_columns(list(df.columns))
    date_col = mapping["date"]
    sales_col = mapping["sales"]
    item_col = mapping["item"]

    if date_col is None or sales_col is None:
        raise ValueError(
            "Could not auto-detect required columns. Please include at least a date column "
            "(e.g. `date`, `timestamp`) and a sales quantity column (e.g. `sales`, `qty`, `units_sold`). "
            f"Found columns: {list(df.columns)}"
        )

    work = df.copy()
    work["_date"] = pd.to_datetime(work[date_col], errors="coerce")
    work["_sales"] = pd.to_numeric(work[sales_col], errors="coerce")
    work = work.dropna(subset=["_date", "_sales"])
    work["_sales"] = work["_sales"].clip(lower=0.0)

    if len(work) < 3:
        raise ValueError("Need at least 3 valid (date, sales) rows to generate a forecast.")

    if item_col is not None:
        work["_item"] = work[item_col].astype(str).str.strip().replace("", "Item")
    else:
        work["_item"] = "All Items"

    # Aggregate to daily totals per item
    work["_day"] = work["_date"].dt.normalize()
    daily = work.groupby(["_item", "_day"], as_index=False)["_sales"].sum()
    daily = daily.sort_values(["_item", "_day"])

    h = max(1, min(int(horizon_days), 30))
    item_forecasts: list[dict[str, Any]] = []
    preview_series: list[dict[str, Any]] = []

    top_items = (
        daily.groupby("_item")["_sales"].sum().sort_values(ascending=False).head(10).index.tolist()
    )
    last_overall_day = daily["_day"].max()

    for idx, item_name in enumerate(top_items):
        sub = daily[daily["_item"] == item_name].sort_values("_day")
        vals = sub["_sales"].to_numpy(dtype=np.float64)
        days = sub["_day"]

        # Simple EWMA level + weekday multiplier + residual spread for honest P10/P50/P90
        alpha = 0.35
        level = float(vals[0])
        for v in vals[1:]:
            level = alpha * float(v) + (1.0 - alpha) * level

        mean_all = float(np.mean(vals)) or 1.0
        std_val = float(np.std(vals)) if len(vals) >= 2 else max(mean_all * 0.25, 1.0)
        dow_means = sub.assign(_dow=days.dt.day_of_week).groupby("_dow")["_sales"].mean().to_dict()

        points = []
        tot_p10 = 0.0
        tot_p50 = 0.0
        tot_p90 = 0.0
        for step in range(1, h + 1):
            f_day = last_overall_day + pd.Timedelta(days=step)
            dow = int(f_day.day_of_week)
            dow_mult = (float(dow_means.get(dow, mean_all)) / mean_all) if len(vals) >= 14 else 1.0
            dow_mult = min(max(dow_mult, 0.55), 1.65)
            p50 = max(0.0, level * dow_mult)
            spread = max(1.2816 * std_val * np.sqrt(1.0 + 0.06 * step), p50 * 0.15)
            p10 = max(0.0, p50 - spread)
            p90 = p50 + spread
            tot_p10 += p10
            tot_p50 += p50
            tot_p90 += p90
            pt = {
                "date": f_day.strftime("%Y-%m-%d"),
                "p10": round(p10, 1),
                "p50": round(p50, 1),
                "p90": round(p90, 1),
            }
            points.append(pt)
            if idx == 0:
                preview_series.append(pt)

        item_forecasts.append(
            {
                "item_name": item_name,
                "history_days": int(len(sub)),
                "avg_daily_actual": round(float(np.mean(vals)), 1),
                "forecast_total_p10": round(tot_p10, 1),
                "forecast_total_p50": round(tot_p50, 1),
                "forecast_total_p90": round(tot_p90, 1),
                "recommended_stock": int(round(tot_p50 + 0.25 * (tot_p90 - tot_p50))),
                "daily_points": points,
            }
        )

    return {
        "filename": filename,
        "rows_parsed": int(len(work)),
        "detected_columns": list(df.columns),
        "auto_mapping": mapping,
        "date_range": {
            "start": work["_day"].min().strftime("%Y-%m-%d"),
            "end": work["_day"].max().strftime("%Y-%m-%d"),
        },
        "horizon_days": h,
        "items_forecasted": len(item_forecasts),
        "forecasts": item_forecasts,
        "primary_item_preview": preview_series,
        "data_label": "USER_UPLOADED",
        "method": "Auto-mapped daily EWMA + weekday profile with residual-calibrated P10–P90 bands.",
    }
