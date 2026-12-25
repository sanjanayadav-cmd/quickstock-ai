""""Gut vs AI" backtest engine evaluated on the strictly unseen 60-day test holdout.

Compares:
- Gut rule (typical shopkeeper heuristic): Trailing 7-day average daily demand,
  with a flat +30% boost on festival days across EVERY item indiscriminately.
- AI rule (QuickStock): Real trained XGBoost P10–P90 quantile forecasts combined
  with each SKU's Newsvendor critical ratio CR = Cu / (Cu + Co), so perishables
  stay lean while shelf-stable high-margin items carry smart buffer.

Every metric is computed from REAL model predictions and cached to
`backend/artifacts/gut_vs_ai_backtest.json` so production serves exact figures
without loading the 33 MB raw dataset.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xgboost as xgb

from app.services.restock_planner import compute_critical_ratio
from ml.catalog import CATEGORIES, ITEMS, STORES
from ml.features import FEATURE_COLUMNS, add_calendar_cyclical_features, build_lag_features_grouped
from ml.generate_data import DEFAULT_OUTPUT_PATH

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent
ARTIFACTS_DIR = BACKEND_DIR / "artifacts"
BACKTEST_JSON_PATH = ARTIFACTS_DIR / "gut_vs_ai_backtest.json"
METRICS_MD_PATH = REPO_ROOT / "docs" / "METRICS.md"
TEST_DAYS = 60


def _evaluate_policy(
    actual: np.ndarray,
    stocked: np.ndarray,
    co_per_unit: np.ndarray,
    cu_per_unit: np.ndarray,
    cost_per_unit: np.ndarray,
) -> dict[str, Any]:
    """Compute honest daily retail inventory metrics."""
    stocked_int = np.maximum(np.rint(stocked), 0.0)
    shortage = np.maximum(actual - stocked_int, 0.0)
    leftover = np.maximum(stocked_int - actual, 0.0)

    total_actual = float(np.sum(actual)) or 1.0
    total_stocked = float(np.sum(stocked_int)) or 1.0

    # Waste % = leftover units / units stocked; Stockout % = unmet demand / total demand
    waste_units = float(np.sum(leftover))
    shortage_units = float(np.sum(shortage))
    waste_pct = waste_units / total_stocked * 100.0
    stockout_pct = shortage_units / total_actual * 100.0
    stockout_day_rate_pct = float(np.mean(shortage > 0) * 100.0)

    spoilage_cost_inr = float(np.sum(leftover * co_per_unit))
    stockout_cost_inr = float(np.sum(shortage * cu_per_unit))
    total_cost_inr = spoilage_cost_inr + stockout_cost_inr
    capital_tied_inr = float(np.sum(stocked_int * cost_per_unit))

    return {
        "total_actual_units": round(total_actual, 0),
        "total_stocked_units": round(total_stocked, 0),
        "waste_units": round(waste_units, 0),
        "shortage_units": round(shortage_units, 0),
        "waste_pct": round(waste_pct, 2),
        "stockout_pct": round(stockout_pct, 2),
        "stockout_event_rate_pct": round(stockout_day_rate_pct, 2),
        "spoilage_cost_inr": round(spoilage_cost_inr, 2),
        "stockout_cost_inr": round(stockout_cost_inr, 2),
        "total_error_cost_inr": round(total_cost_inr, 2),
        "capital_tied_inr": round(capital_tied_inr, 2),
    }


def run_and_cache_backtest(
    raw_path: Path = DEFAULT_OUTPUT_PATH,
    artifacts_dir: Path = ARTIFACTS_DIR,
    save_json: bool = True,
) -> dict[str, Any]:
    """Run the real 60-day unseen daily backtest using the saved XGBoost quantile models."""
    if not raw_path.exists():
        raise FileNotFoundError(f"Raw dataset missing at {raw_path}. Run `python -m ml.generate_data` first.")

    df = pd.read_parquet(raw_path)
    ts_max = pd.Timestamp(df["timestamp"].max())
    test_start = ts_max - pd.Timedelta(days=TEST_DAYS) + pd.Timedelta(hours=1)
    # Keep 14 extra days before test_start for clean lag_168 + rolling_168 + gut 7-day baseline
    cutoff = test_start - pd.Timedelta(days=14)
    sub = df[df["timestamp"] >= cutoff].copy().reset_index(drop=True)
    del df

    sub = add_calendar_cyclical_features(sub)
    sub = build_lag_features_grouped(sub, target_col="units_sold", sort=True)
    test_df = sub[sub["timestamp"] >= test_start].copy().reset_index(drop=True)
    del sub

    X_test = test_df[FEATURE_COLUMNS].to_numpy(dtype=np.float32)

    q10_model = xgb.XGBRegressor()
    q10_model.load_model(str(artifacts_dir / "xgb_q10.json"))
    q50_model = xgb.XGBRegressor()
    q50_model.load_model(str(artifacts_dir / "xgb_q50.json"))
    q90_model = xgb.XGBRegressor()
    q90_model.load_model(str(artifacts_dir / "xgb_q90.json"))

    p10_h = np.maximum(q10_model.predict(X_test), 0.0)
    p50_h = np.maximum(q50_model.predict(X_test), p10_h)
    p90_h = np.maximum(q90_model.predict(X_test), p50_h)

    test_df["p10"] = p10_h
    test_df["p50"] = p50_h
    test_df["p90"] = p90_h
    test_df["s_low"] = np.maximum(p50_h - p10_h, 0.0)
    test_df["s_high"] = np.maximum(p90_h - p50_h, 0.0)
    test_df["s_low_sq"] = test_df["s_low"] ** 2
    test_df["s_high_sq"] = test_df["s_high"] ** 2
    test_df["date"] = test_df["timestamp"].dt.normalize()

    # Aggregate hourly predictions to daily store-item replenishment decisions
    # using variance pooling (mild intra-day correlation rho=0.08) instead of naive sum of P10/P90
    daily = (
        test_df.groupby(["store_idx", "item_idx", "category_idx", "date"], as_index=False)
        .agg(
            actual=("units_sold", "sum"),
            p50=("p50", "sum"),
            sum_low=("s_low", "sum"),
            sum_high=("s_high", "sum"),
            sq_low=("s_low_sq", "sum"),
            sq_high=("s_high_sq", "sum"),
            is_festival=("is_festival", "max"),
        )
        .sort_values(["store_idx", "item_idx", "date"])
        .reset_index(drop=True)
    )
    rho = 0.08
    spread_low = np.sqrt(np.maximum(0.0, daily["sq_low"] + rho * (daily["sum_low"] ** 2 - daily["sq_low"])))
    spread_high = np.sqrt(np.maximum(0.0, daily["sq_high"] + rho * (daily["sum_high"] ** 2 - daily["sq_high"])))
    daily["p10"] = np.maximum(0.0, daily["p50"] - spread_low)
    daily["p90"] = daily["p50"] + spread_high
    daily_cov = float(np.mean((daily["actual"] >= daily["p10"]) & (daily["actual"] <= daily["p90"])) * 100.0)
    print(f"Daily pooled P10-P90 empirical coverage: {daily_cov:.2f}%")

    # Gut rule baseline: trailing 7-day average daily demand (strictly shifted by 1 day!)
    daily["trailing_7d_avg"] = (
        daily.groupby(["store_idx", "item_idx"], sort=False)["actual"]
        .shift(1)
        .groupby([daily["store_idx"], daily["item_idx"]], sort=False)
        .rolling(window=7, min_periods=1)
        .mean()
        .reset_index(level=[0, 1], drop=True)
    )
    # Drop day 1 per series where trailing_7d_avg is NaN
    daily = daily.dropna(subset=["trailing_7d_avg"]).reset_index(drop=True)

    # Attach exact per-SKU Newsvendor parameters
    cr_arr = np.zeros(len(ITEMS), dtype=np.float64)
    cu_arr = np.zeros(len(ITEMS), dtype=np.float64)
    co_arr = np.zeros(len(ITEMS), dtype=np.float64)
    cost_arr = np.zeros(len(ITEMS), dtype=np.float64)
    for it in ITEMS:
        cr, cu, co = compute_critical_ratio(it.cost_inr, it.price_inr, it.stockout_cost_inr, it.perishability_days)
        cr_arr[it.item_idx] = cr
        cu_arr[it.item_idx] = cu
        co_arr[it.item_idx] = co
        cost_arr[it.item_idx] = it.cost_inr

    i_idx = daily["item_idx"].to_numpy(dtype=np.int64)
    cr_col = cr_arr[i_idx]
    cu_col = cu_arr[i_idx]
    co_col = co_arr[i_idx]
    cost_col = cost_arr[i_idx]

    actual = daily["actual"].to_numpy(dtype=np.float64)
    is_fest = daily["is_festival"].to_numpy(dtype=np.int8)

    # Policy 1: Gut rule (flat +30% on festival days across EVERY item)
    gut_stock = daily["trailing_7d_avg"].to_numpy(dtype=np.float64) * np.where(is_fest == 1, 1.30, 1.0)

    # Policy 2: QuickStock AI (XGBoost P10-P90 quantile mapped by Newsvendor critical ratio)
    frac = np.clip((cr_col - 0.10) / 0.80, 0.0, 1.0)
    ai_stock = daily["p10"].to_numpy(dtype=np.float64) + frac * (
        daily["p90"].to_numpy(dtype=np.float64) - daily["p10"].to_numpy(dtype=np.float64)
    )

    gut_overall = _evaluate_policy(actual, gut_stock, co_col, cu_col, cost_col)
    ai_overall = _evaluate_policy(actual, ai_stock, co_col, cu_col, cost_col)

    fm = is_fest == 1
    gut_fest = _evaluate_policy(actual[fm], gut_stock[fm], co_col[fm], cu_col[fm], cost_col[fm])
    ai_fest = _evaluate_policy(actual[fm], ai_stock[fm], co_col[fm], cu_col[fm], cost_col[fm])

    money_saved_inr = round(gut_overall["total_error_cost_inr"] - ai_overall["total_error_cost_inr"], 2)
    money_saved_pct = round(
        (money_saved_inr / max(gut_overall["total_error_cost_inr"], 1.0)) * 100.0, 2
    )
    fest_saved_inr = round(gut_fest["total_error_cost_inr"] - ai_fest["total_error_cost_inr"], 2)
    fest_saved_pct = round((fest_saved_inr / max(gut_fest["total_error_cost_inr"], 1.0)) * 100.0, 2)

    # Annualized projection across these 10 stores based strictly on measured per-day rate
    n_days_eval = int(daily["date"].nunique())
    annualized_saved_inr = round(money_saved_inr * (365.0 / max(n_days_eval, 1)), 2)

    by_category = []
    cat_idx_arr = daily["category_idx"].to_numpy(dtype=np.int64)
    for ci, cname in enumerate(CATEGORIES):
        cm = cat_idx_arr == ci
        if not np.any(cm):
            continue
        gc = _evaluate_policy(actual[cm], gut_stock[cm], co_col[cm], cu_col[cm], cost_col[cm])
        ac = _evaluate_policy(actual[cm], ai_stock[cm], co_col[cm], cu_col[cm], cost_col[cm])
        saved_c = round(gc["total_error_cost_inr"] - ac["total_error_cost_inr"], 2)
        by_category.append(
            {
                "category": cname,
                "gut_waste_pct": gc["waste_pct"],
                "ai_waste_pct": ac["waste_pct"],
                "gut_stockout_pct": gc["stockout_pct"],
                "ai_stockout_pct": ac["stockout_pct"],
                "gut_cost_inr": gc["total_error_cost_inr"],
                "ai_cost_inr": ac["total_error_cost_inr"],
                "money_saved_inr": saved_c,
            }
        )
    by_category.sort(key=lambda r: r["money_saved_inr"], reverse=True)

    result: dict[str, Any] = {
        "is_synthetic": True,
        "data_label": "SYNTHETIC",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "period": {
            "start_date": daily["date"].min().strftime("%Y-%m-%d"),
            "end_date": daily["date"].max().strftime("%Y-%m-%d"),
            "days_evaluated": n_days_eval,
            "festival_days_count": int(daily[daily["is_festival"] == 1]["date"].nunique()),
            "store_item_days": int(len(daily)),
            "stores_count": len(STORES),
            "items_count": len(ITEMS),
        },
        "rules": {
            "gut_rule": "Trailing 7-day average daily demand; flat +30% on festival days across every item.",
            "ai_rule": "XGBoost P10–P90 quantile forecast scaled by each SKU's Newsvendor critical ratio CR = Cu/(Cu+Co).",
        },
        "overall": {
            "gut": gut_overall,
            "ai": ai_overall,
            "money_saved_inr": money_saved_inr,
            "money_saved_pct": money_saved_pct,
            "annualized_saved_10_stores_inr": annualized_saved_inr,
            "waste_delta_pct_pts": round(gut_overall["waste_pct"] - ai_overall["waste_pct"], 2),
            "stockout_delta_pct_pts": round(gut_overall["stockout_pct"] - ai_overall["stockout_pct"], 2),
        },
        "festival_days": {
            "gut": gut_fest,
            "ai": ai_fest,
            "money_saved_inr": fest_saved_inr,
            "money_saved_pct": fest_saved_pct,
            "waste_delta_pct_pts": round(gut_fest["waste_pct"] - ai_fest["waste_pct"], 2),
            "stockout_delta_pct_pts": round(gut_fest["stockout_pct"] - ai_fest["stockout_pct"], 2),
        },
        "by_category": by_category,
    }

    if save_json:
        artifacts_dir.mkdir(parents=True, exist_ok=True)
        with open(artifacts_dir / "gut_vs_ai_backtest.json", "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)
        _append_backtest_to_metrics_md(result)

    return result


def _append_backtest_to_metrics_md(bt: dict[str, Any]) -> None:
    """Append or replace the Section 7 Gut vs AI backtest table in docs/METRICS.md."""
    if not METRICS_MD_PATH.exists():
        return
    text = METRICS_MD_PATH.read_text(encoding="utf-8")
    marker = "\n## 7. Gut vs AI Backtest"
    if marker in text:
        text = text.split(marker)[0].rstrip() + "\n"

    g = bt["overall"]["gut"]
    a = bt["overall"]["ai"]
    gf = bt["festival_days"]["gut"]
    af = bt["festival_days"]["ai"]
    section = f"""
## 7. Gut vs AI Backtest (Held-Out {bt['period']['days_evaluated']} Days, {bt['period']['store_item_days']:,} Store-Item-Days)

- **Period:** `{bt['period']['start_date']}` → `{bt['period']['end_date']}` (includes **Diwali 2026**, `{bt['period']['festival_days_count']}` festival days)
- **Gut rule:** {bt['rules']['gut_rule']}
- **AI rule:** {bt['rules']['ai_rule']}

| Metric | Gut Rule | QuickStock AI | Change |
| --- | ---: | ---: | ---: |
| Waste % (overall) | {g['waste_pct']:.2f}% | **{a['waste_pct']:.2f}%** | {a['waste_pct'] - g['waste_pct']:+.2f} pts |
| Stockout % (overall) | {g['stockout_pct']:.2f}% | **{a['stockout_pct']:.2f}%** | {a['stockout_pct'] - g['stockout_pct']:+.2f} pts |
| Spoilage + Stockout Cost (INR) | ₹{g['total_error_cost_inr']:,.0f} | **₹{a['total_error_cost_inr']:,.0f}** | **₹{bt['overall']['money_saved_inr']:,.0f} saved ({bt['overall']['money_saved_pct']:.1f}%)** |
| Festival Days Waste % | {gf['waste_pct']:.2f}% | **{af['waste_pct']:.2f}%** | {af['waste_pct'] - gf['waste_pct']:+.2f} pts |
| Festival Days Stockout % | {gf['stockout_pct']:.2f}% | **{af['stockout_pct']:.2f}%** | {af['stockout_pct'] - gf['stockout_pct']:+.2f} pts |
| Festival Days Cost (INR) | ₹{gf['total_error_cost_inr']:,.0f} | **₹{af['total_error_cost_inr']:,.0f}** | **₹{bt['festival_days']['money_saved_inr']:,.0f} saved ({bt['festival_days']['money_saved_pct']:.1f}%)** |

- **Projected annualized savings (10 stores at measured daily rate):** **₹{bt['overall']['annualized_saved_10_stores_inr']:,.0f} / year** (*SYNTHETIC data*)
"""
    METRICS_MD_PATH.write_text(text + section, encoding="utf-8")


def load_cached_backtest(path: Path = BACKTEST_JSON_PATH) -> dict[str, Any]:
    """Load precomputed real backtest JSON (fast, zero-memory path for API/production)."""
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return run_and_cache_backtest()


if __name__ == "__main__":
    res = run_and_cache_backtest()
    print(f"Gut vs AI backtest complete ({res['period']['store_item_days']:,} store-item-days):")
    print(f"  Overall saved: INR {res['overall']['money_saved_inr']:,.0f} ({res['overall']['money_saved_pct']:.1f}%)")
    print(f"  Waste: {res['overall']['gut']['waste_pct']:.2f}% -> {res['overall']['ai']['waste_pct']:.2f}%")
    print(f"  Stockout: {res['overall']['gut']['stockout_pct']:.2f}% -> {res['overall']['ai']['stockout_pct']:.2f}%")
    print(f"  Festival saved: INR {res['festival_days']['money_saved_inr']:,.0f} ({res['festival_days']['money_saved_pct']:.1f}%)")
