"""Train & evaluate QuickStock AI forecasting models with a strict time-based split.

Models trained:
1. Seasonal Naive baseline (same hour last week: lag_168) — no training needed
2. XGBoost Point model (reg:squarederror)
3. XGBoost Quantile models (reg:quantileerror for P10, P50, P90)

Outputs:
- backend/artifacts/xgb_point.json (compact XGBoost native format)
- backend/artifacts/xgb_q10.json, xgb_q50.json, xgb_q90.json
- backend/artifacts/serving_snapshot.parquet (last 14 days for fast online serving)
- backend/artifacts/inventory_seed.json (deterministic current stock positions)
- backend/artifacts/metrics.json (exact evaluation metrics)
- docs/METRICS.md (human-readable report from REAL code output)
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb

from ml.catalog import CATEGORIES, ITEMS, STORES
from ml.features import (
    FEATURE_COLUMNS,
    add_calendar_cyclical_features,
    build_lag_features_grouped,
    compute_metrics,
    pinball_loss,
)
from ml.generate_data import DEFAULT_OUTPUT_PATH, generate_synthetic_sales

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
ARTIFACTS_DIR = BACKEND_DIR / "artifacts"
METRICS_MD_PATH = REPO_ROOT / "docs" / "METRICS.md"

TEST_DAYS = 60  # Strictly unseen final 60 days (includes Diwali 2026!)
MAX_TRAIN_ROWS = 1_400_000  # Stratified/uniform cap on older train hours for fast training & lean memory
SNAPSHOT_DAYS = 14  # Keep last 14 days (336h) for lag_168 + rolling_168 + live charts


def _make_inventory_seed(snapshot: pd.DataFrame, seed: int = 42) -> list[dict[str, Any]]:
    """Create realistic current stock levels anchored to each SKU's next-24h expected demand."""
    rng = np.random.default_rng(seed)
    recent_24h = (
        snapshot[snapshot["timestamp"] >= snapshot["timestamp"].max() - pd.Timedelta(hours=23)]
        .groupby(["store_idx", "item_idx"], as_index=False)["units_sold"]
        .sum()
        .rename(columns={"units_sold": "sold_last_24h"})
    )
    avg_daily = (
        snapshot.groupby(["store_idx", "item_idx"], as_index=False)["units_sold"]
        .mean()
        .rename(columns={"units_sold": "avg_hourly"})
    )
    avg_daily["avg_daily"] = avg_daily["avg_hourly"] * 24.0
    merged = avg_daily.merge(recent_24h, on=["store_idx", "item_idx"], how="left").fillna(0.0)

    records: list[dict[str, Any]] = []
    # Intentionally mix critical (<0.5d), low (<1.0d), healthy (1.2-3.5d), and overstock (>5.5d)
    for row in merged.itertuples(index=False):
        s_idx = int(row.store_idx)
        i_idx = int(row.item_idx)
        store = STORES[s_idx]
        item = ITEMS[i_idx]
        daily = max(float(row.avg_daily), 1.0)

        roll = rng.random()
        if roll < 0.10:
            days_cover = rng.uniform(0.15, 0.48)  # critical stockout risk
        elif roll < 0.25:
            days_cover = rng.uniform(0.50, 0.98)  # low stock
        elif roll < 0.85:
            days_cover = rng.uniform(1.2, 3.8)  # healthy
        else:
            days_cover = rng.uniform(5.2, 8.5)  # overstock risk

        on_hand = max(0, int(round(daily * days_cover)))
        records.append(
            {
                "store_id": store.store_id,
                "item_id": item.item_id,
                "on_hand": on_hand,
                "reorder_point": max(2, int(round(daily * 1.2))),
                "par_level": max(5, int(round(daily * 2.5))),
                "avg_daily_units": round(daily, 2),
                "sold_last_24h": round(float(row.sold_last_24h), 1),
            }
        )
    return records


def _write_metrics_markdown(metrics: dict[str, Any]) -> None:
    """Write docs/METRICS.md strictly from real evaluated output."""
    naive = metrics["overall"]["naive_baseline"]
    xgb_pt = metrics["overall"]["xgboost_point"]
    xgb_q50 = metrics["overall"]["xgboost_q50"]
    fest_naive = metrics["festival_days"]["naive_baseline"]
    fest_xgb = metrics["festival_days"]["xgboost_point"]
    nonfest_naive = metrics["non_festival_days"]["naive_baseline"]
    nonfest_xgb = metrics["non_festival_days"]["xgboost_point"]
    q_cov = metrics["quantile_calibration"]
    sizes = metrics["model_sizes_mb"]

    wape_delta = round(naive["wape_pct"] - xgb_pt["wape_pct"], 2)
    wape_rel = round(wape_delta / naive["wape_pct"] * 100.0, 1) if naive["wape_pct"] > 0 else 0.0
    fest_wape_delta = round(fest_naive["wape_pct"] - fest_xgb["wape_pct"], 2)
    fest_wape_rel = round(fest_wape_delta / fest_naive["wape_pct"] * 100.0, 1) if fest_naive["wape_pct"] > 0 else 0.0

    cat_rows = []
    for cat in metrics["by_category"]:
        cat_rows.append(
            f"| {cat['category']} | {cat['naive_wape_pct']:.2f}% | {cat['xgb_wape_pct']:.2f}% | "
            f"{cat['naive_mape_pct']:.2f}% | {cat['xgb_mape_pct']:.2f}% | {cat['n_rows']:,} |"
        )
    cat_table = "\n".join(cat_rows)

    fi_rows = []
    for feat in metrics["top_features"][:12]:
        fi_rows.append(f"| `{feat['feature']}` | {feat['importance']:.4f} |")
    fi_table = "\n".join(fi_rows)

    content = f"""# QuickStock AI — Model Evaluation Metrics

> **Data notice:** All figures below were produced on **SYNTHETIC** hourly retail sales data generated deterministically by `backend/ml/generate_data.py` (`seed=42`). Every number is real code output recorded in `backend/artifacts/metrics.json`.

- **Generated at (UTC):** `{metrics['generated_at']}`
- **Dataset:** `{metrics['dataset']['n_stores']}` stores × `{metrics['dataset']['n_items']}` items × `{metrics['dataset']['n_hours_per_series']:,}` hours (`{metrics['dataset']['total_rows']:,}` total rows)
- **Date span:** `{metrics['dataset']['start_date']}` → `{metrics['dataset']['end_date']}`
- **Train split (strictly past):** `{metrics['split']['train_start']}` → `{metrics['split']['train_end']}` (`{metrics['split']['train_rows_available']:,}` rows available, `{metrics['split']['train_rows_used']:,}` rows used for fitting)
- **Test split (strictly unseen future, {metrics['split']['test_days']} days):** `{metrics['split']['test_start']}` → `{metrics['split']['test_end']}` (`{metrics['split']['test_rows']:,}` rows — includes **Diwali 2026**)
- **Training runtime:** `{metrics['training_seconds']:.1f}s`

## 1. Overall Unseen Test Performance

> `MAPE` is computed on hours where `actual >= 1` unit (avoiding division by zero on closed/quiet hours). `WAPE` is computed over **all** hours (`sum(|y - ŷ|) / sum(y)`).

| Model | WAPE (%) | MAPE (%) | MAE (units/hr) | RMSE (units/hr) |
| --- | ---: | ---: | ---: | ---: |
| Seasonal Naive (`same hour last week`) | {naive['wape_pct']:.2f}% | {naive['mape_pct']:.2f}% | {naive['mae']:.4f} | {naive['rmse']:.4f} |
| **XGBoost Point (`reg:squarederror`)** | **{xgb_pt['wape_pct']:.2f}%** | **{xgb_pt['mape_pct']:.2f}%** | **{xgb_pt['mae']:.4f}** | **{xgb_pt['rmse']:.4f}** |
| XGBoost Median (`P50 quantile`) | {xgb_q50['wape_pct']:.2f}% | {xgb_q50['mape_pct']:.2f}% | {xgb_q50['mae']:.4f} | {xgb_q50['rmse']:.4f} |

- **WAPE improvement vs Seasonal Naive:** **{wape_delta:.2f} percentage points ({wape_rel:.1f}% relative error reduction)**

## 2. Festival Days vs Non-Festival Days (Unseen Test Set)

| Slice | Rows | Naive WAPE | XGBoost WAPE | Naive MAPE | XGBoost MAPE |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Festival days** | {metrics['festival_days']['n_rows']:,} | {fest_naive['wape_pct']:.2f}% | **{fest_xgb['wape_pct']:.2f}%** | {fest_naive['mape_pct']:.2f}% | **{fest_xgb['mape_pct']:.2f}%** |
| Non-festival days | {metrics['non_festival_days']['n_rows']:,} | {nonfest_naive['wape_pct']:.2f}% | **{nonfest_xgb['wape_pct']:.2f}%** | {nonfest_naive['mape_pct']:.2f}% | **{nonfest_xgb['mape_pct']:.2f}%** |

- **Festival-day WAPE reduction vs Naive:** **{fest_wape_delta:.2f} percentage points ({fest_wape_rel:.1f}% relative)**

## 3. Quantile Forecast Range Calibration (P10 – P90)

| Metric | Target | Measured |
| --- | ---: | ---: |
| Empirical P10–P90 coverage (all test hours) | ~80.0% | **{q_cov['coverage_all_pct']:.2f}%** |
| Empirical P10–P90 coverage (active hours, `actual >= 1`) | ~80.0% | **{q_cov['coverage_nonzero_pct']:.2f}%** |
| Mean interval width (P90 − P10, units/hr) | — | {q_cov['mean_interval_width']:.3f} |
| Below P10 rate | ~10.0% | {q_cov['below_p10_pct']:.2f}% |
| Above P90 rate | ~10.0% | {q_cov['above_p90_pct']:.2f}% |
| Pinball loss P10 / P50 / P90 | lower is better | {q_cov['pinball_p10']:.4f} / {q_cov['pinball_p50']:.4f} / {q_cov['pinball_p90']:.4f} |

## 4. Category Breakdown (Unseen Test Set)

| Category | Naive WAPE | XGBoost WAPE | Naive MAPE | XGBoost MAPE | Test Rows |
| --- | ---: | ---: | ---: | ---: | ---: |
{cat_table}

## 5. Top XGBoost Features (Gain Importance)

| Feature | Importance |
| --- | ---: |
{fi_table}

## 6. Serialized Model Artifact Sizes

| Artifact | Size (MB) |
| --- | ---: |
| `xgb_point.json` | {sizes['xgb_point.json']:.2f} MB |
| `xgb_q10.json` | {sizes['xgb_q10.json']:.2f} MB |
| `xgb_q50.json` | {sizes['xgb_q50.json']:.2f} MB |
| `xgb_q90.json` | {sizes['xgb_q90.json']:.2f} MB |
| `serving_snapshot.parquet` | {sizes['serving_snapshot.parquet']:.2f} MB |
"""
    METRICS_MD_PATH.parent.mkdir(parents=True, exist_ok=True)
    METRICS_MD_PATH.write_text(content, encoding="utf-8")


def train_and_evaluate(raw_path: Path = DEFAULT_OUTPUT_PATH, seed: int = 42) -> dict[str, Any]:
    t0 = time.perf_counter()
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    if not raw_path.exists():
        print(f"Raw dataset not found at {raw_path}; generating...")
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        df = generate_synthetic_sales(seed=seed)
        df.to_parquet(raw_path, index=False, compression="snappy")
    else:
        print(f"Loading raw synthetic dataset from {raw_path}...")
        df = pd.read_parquet(raw_path)

    total_rows = len(df)
    ts_min = pd.Timestamp(df["timestamp"].min())
    ts_max = pd.Timestamp(df["timestamp"].max())
    n_hours_per_series = int(df["timestamp"].nunique())

    # Save raw compact serving snapshot BEFORE dropping initial lag rows
    snap_cutoff = ts_max - pd.Timedelta(days=SNAPSHOT_DAYS) + pd.Timedelta(hours=1)
    snapshot_df = df[df["timestamp"] >= snap_cutoff].copy()
    snapshot_path = ARTIFACTS_DIR / "serving_snapshot.parquet"
    snapshot_df.to_parquet(snapshot_path, index=False, compression="snappy")
    print(f"Saved serving snapshot: {len(snapshot_df):,} rows ({snapshot_path.stat().st_size / 1e6:.2f} MB)")

    # Build deterministic inventory seed
    inv_seed = _make_inventory_seed(snapshot_df, seed=seed)
    with open(ARTIFACTS_DIR / "inventory_seed.json", "w", encoding="utf-8") as f:
        json.dump(inv_seed, f, indent=2)

    # Feature engineering (already sorted by store_idx, item_idx, timestamp per generator)
    print("Engineering cyclical calendar and strictly lagged rolling features...")
    df = add_calendar_cyclical_features(df)
    df = build_lag_features_grouped(df, target_col="units_sold", sort=False)

    # Drop the first 168 hours per series where lag_168 is NaN
    df = df.dropna(subset=["lag_168"]).reset_index(drop=True)

    # Strict time-based split
    test_start = ts_max - pd.Timedelta(days=TEST_DAYS) + pd.Timedelta(hours=1)
    train_mask = df["timestamp"] < test_start
    test_mask = df["timestamp"] >= test_start

    train_idx = np.flatnonzero(train_mask.to_numpy())
    test_idx = np.flatnonzero(test_mask.to_numpy())

    train_start_str = str(pd.Timestamp(df["timestamp"].iloc[train_idx[0]]))
    train_end_str = str(pd.Timestamp(df["timestamp"].iloc[train_idx[-1]]))
    test_start_str = str(pd.Timestamp(df["timestamp"].iloc[test_idx[0]]))
    test_end_str = str(pd.Timestamp(df["timestamp"].iloc[test_idx[-1]]))

    # Deterministic subsample on train rows only (test set stays 100% intact & unseen!)
    rng = np.random.default_rng(seed)
    if len(train_idx) > MAX_TRAIN_ROWS:
        chosen_train_idx = np.sort(rng.choice(train_idx, size=MAX_TRAIN_ROWS, replace=False))
    else:
        chosen_train_idx = train_idx

    print(
        f"Split: train={len(chosen_train_idx):,} (from {len(train_idx):,} available) | "
        f"test={len(test_idx):,} ({test_start_str} -> {test_end_str})"
    )

    X_train = df.iloc[chosen_train_idx][FEATURE_COLUMNS].to_numpy(dtype=np.float32)
    y_train = df.iloc[chosen_train_idx]["units_sold"].to_numpy(dtype=np.float32)

    X_test = df.iloc[test_idx][FEATURE_COLUMNS].to_numpy(dtype=np.float32)
    y_test = df.iloc[test_idx]["units_sold"].to_numpy(dtype=np.float32)
    y_naive = df.iloc[test_idx]["lag_168"].to_numpy(dtype=np.float32)
    test_is_fest = df.iloc[test_idx]["is_festival"].to_numpy(dtype=np.int8)
    test_cat_idx = df.iloc[test_idx]["category_idx"].to_numpy(dtype=np.int8)

    # Free massive DataFrame early to keep peak RAM low
    del df

    # 1. XGBoost Point model
    print("Training XGBoost point model (reg:squarederror)...")
    common_params: dict[str, Any] = {
        "n_estimators": 240,
        "max_depth": 6,
        "learning_rate": 0.06,
        "subsample": 0.8,
        "colsample_bytree": 0.85,
        "min_child_weight": 8,
        "reg_lambda": 2.0,
        "tree_method": "hist",
        "max_bin": 128,
        "random_state": seed,
        "n_jobs": -1,
    }
    point_model = xgb.XGBRegressor(objective="reg:squarederror", eval_metric="rmse", **common_params)
    point_model.fit(X_train, y_train, verbose=False)
    point_model.save_model(str(ARTIFACTS_DIR / "xgb_point.json"))

    pred_point = np.maximum(point_model.predict(X_test), 0.0)

    # 2. XGBoost Quantile models (P10, P50, P90)
    quantile_preds: dict[str, np.ndarray] = {}
    q_params = {**common_params, "n_estimators": 200, "max_depth": 5}
    for label, alpha in [("q10", 0.10), ("q50", 0.50), ("q90", 0.90)]:
        print(f"Training XGBoost quantile model ({label}, alpha={alpha})...")
        qm = xgb.XGBRegressor(objective="reg:quantileerror", quantile_alpha=alpha, **q_params)
        qm.fit(X_train, y_train, verbose=False)
        qm.save_model(str(ARTIFACTS_DIR / f"xgb_{label}.json"))
        quantile_preds[label] = np.maximum(qm.predict(X_test), 0.0)

    # Enforce monotonic non-crossing quantiles
    p10 = quantile_preds["q10"]
    p50 = np.maximum(quantile_preds["q50"], p10)
    p90 = np.maximum(quantile_preds["q90"], p50)

    # Evaluate overall
    overall_naive = compute_metrics(y_test, y_naive)
    overall_xgb = compute_metrics(y_test, pred_point)
    overall_q50 = compute_metrics(y_test, p50)

    # Evaluate festival vs non-festival
    fest_mask = test_is_fest == 1
    nonfest_mask = ~fest_mask
    fest_naive = compute_metrics(y_test[fest_mask], y_naive[fest_mask])
    fest_xgb = compute_metrics(y_test[fest_mask], pred_point[fest_mask])
    nonfest_naive = compute_metrics(y_test[nonfest_mask], y_naive[nonfest_mask])
    nonfest_xgb = compute_metrics(y_test[nonfest_mask], pred_point[nonfest_mask])

    # Category breakdown
    by_category: list[dict[str, Any]] = []
    for ci, cname in enumerate(CATEGORIES):
        cm = test_cat_idx == ci
        if not np.any(cm):
            continue
        mn = compute_metrics(y_test[cm], y_naive[cm])
        mx = compute_metrics(y_test[cm], pred_point[cm])
        by_category.append(
            {
                "category": cname,
                "n_rows": int(np.sum(cm)),
                "naive_wape_pct": mn["wape_pct"],
                "xgb_wape_pct": mx["wape_pct"],
                "naive_mape_pct": mn["mape_pct"],
                "xgb_mape_pct": mx["mape_pct"],
            }
        )
    by_category.sort(key=lambda r: r["xgb_wape_pct"])

    # Quantile calibration checks
    in_band_all = (y_test >= p10) & (y_test <= p90)
    nz_mask = y_test >= 1.0
    in_band_nz = (y_test[nz_mask] >= p10[nz_mask]) & (y_test[nz_mask] <= p90[nz_mask])
    quantile_calibration = {
        "coverage_all_pct": round(float(np.mean(in_band_all) * 100.0), 2),
        "coverage_nonzero_pct": round(float(np.mean(in_band_nz) * 100.0), 2),
        "below_p10_pct": round(float(np.mean(y_test < p10) * 100.0), 2),
        "above_p90_pct": round(float(np.mean(y_test > p90) * 100.0), 2),
        "mean_interval_width": round(float(np.mean(p90 - p10)), 3),
        "pinball_p10": round(pinball_loss(y_test, p10, 0.10), 4),
        "pinball_p50": round(pinball_loss(y_test, p50, 0.50), 4),
        "pinball_p90": round(pinball_loss(y_test, p90, 0.90), 4),
    }

    # Feature importances (gain)
    raw_imp = point_model.get_booster().get_score(importance_type="gain")
    feat_scores: list[dict[str, Any]] = []
    total_gain = sum(raw_imp.values()) or 1.0
    for idx, col in enumerate(FEATURE_COLUMNS):
        gain = float(raw_imp.get(f"f{idx}", 0.0))
        feat_scores.append({"feature": col, "importance": round(gain / total_gain, 4)})
    feat_scores.sort(key=lambda r: r["importance"], reverse=True)

    # Save metadata bundle with joblib
    meta = {
        "feature_columns": FEATURE_COLUMNS,
        "categories": CATEGORIES,
        "n_stores": len(STORES),
        "n_items": len(ITEMS),
        "test_days": TEST_DAYS,
        "seed": seed,
    }
    joblib.dump(meta, ARTIFACTS_DIR / "model_meta.joblib")

    artifact_names = [
        "xgb_point.json",
        "xgb_q10.json",
        "xgb_q50.json",
        "xgb_q90.json",
        "serving_snapshot.parquet",
        "model_meta.joblib",
    ]
    sizes_mb = {
        name: round((ARTIFACTS_DIR / name).stat().st_size / (1024 * 1024), 2)
        for name in artifact_names
    }

    elapsed = round(time.perf_counter() - t0, 2)
    metrics: dict[str, Any] = {
        "is_synthetic": True,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "training_seconds": elapsed,
        "dataset": {
            "n_stores": len(STORES),
            "n_items": len(ITEMS),
            "n_hours_per_series": n_hours_per_series,
            "total_rows": total_rows,
            "start_date": str(ts_min),
            "end_date": str(ts_max),
        },
        "split": {
            "method": "time_based_holdout",
            "test_days": TEST_DAYS,
            "train_start": train_start_str,
            "train_end": train_end_str,
            "train_rows_available": int(len(train_idx)),
            "train_rows_used": int(len(chosen_train_idx)),
            "test_start": test_start_str,
            "test_end": test_end_str,
            "test_rows": int(len(test_idx)),
        },
        "overall": {
            "naive_baseline": overall_naive,
            "xgboost_point": overall_xgb,
            "xgboost_q50": overall_q50,
        },
        "festival_days": {
            "n_rows": int(np.sum(fest_mask)),
            "naive_baseline": fest_naive,
            "xgboost_point": fest_xgb,
        },
        "non_festival_days": {
            "n_rows": int(np.sum(nonfest_mask)),
            "naive_baseline": nonfest_naive,
            "xgboost_point": nonfest_xgb,
        },
        "quantile_calibration": quantile_calibration,
        "by_category": by_category,
        "top_features": feat_scores,
        "model_sizes_mb": sizes_mb,
    }

    with open(ARTIFACTS_DIR / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    _write_metrics_markdown(metrics)
    print(f"Done in {elapsed:.1f}s!")
    print(f"Naive WAPE: {overall_naive['wape_pct']:.2f}% | XGBoost WAPE: {overall_xgb['wape_pct']:.2f}%")
    print(f"Festival Naive WAPE: {fest_naive['wape_pct']:.2f}% | Festival XGBoost WAPE: {fest_xgb['wape_pct']:.2f}%")
    print(f"P10-P90 coverage (all / >=1): {quantile_calibration['coverage_all_pct']:.2f}% / {quantile_calibration['coverage_nonzero_pct']:.2f}%")
    print(f"Artifact sizes (MB): {sizes_mb}")
    print(f"Wrote {METRICS_MD_PATH}")
    return metrics


def main() -> None:
    train_and_evaluate()


if __name__ == "__main__":
    main()
