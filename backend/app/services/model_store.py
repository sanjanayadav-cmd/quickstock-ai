"""In-memory model & serving-snapshot manager for QuickStock AI.

Keeps memory footprint compact (ideal for free-tier Render 512MB instances) while
serving real XGBoost point forecasts, P10/P50/P90 ranges, SHAP explanations,
inventory status, and proactive stockout/overstock/festival alerts.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xgboost as xgb

from app.config import settings
from app.services.explainer import ShapExplainerService
from ml.catalog import CATEGORIES, CATEGORY_TO_IDX, ITEM_BY_ID, ITEMS, STORE_BY_ID, STORES
from ml.features import FEATURE_COLUMNS
from ml.generate_data import _build_festival_matrices, load_festivals


def aggregate_quantile_bands(
    p10_h: np.ndarray,
    p50_h: np.ndarray,
    p90_h: np.ndarray,
    intra_day_corr: float = 0.08,
) -> tuple[float, float, float]:
    """Aggregate hourly [P10, P50, P90] quantiles into a realistic multi-hour total band.

    Simply summing hourly P10 and P90 overstates daily uncertainty by ~sqrt(H) because
    hourly noise partially cancels out. Pooling half-spreads with mild intra-day
    correlation preserves honest ~80% coverage across a 24h window.
    """
    mid = float(np.sum(p50_h))
    s_low = np.maximum(p50_h - p10_h, 0.0)
    s_high = np.maximum(p90_h - p50_h, 0.0)
    sum_low = float(np.sum(s_low))
    sum_high = float(np.sum(s_high))
    sq_low = float(np.sum(s_low * s_low))
    sq_high = float(np.sum(s_high * s_high))
    rho = float(min(max(intra_day_corr, 0.0), 1.0))
    spread_low = math.sqrt(max(0.0, sq_low + rho * (sum_low * sum_low - sq_low)))
    spread_high = math.sqrt(max(0.0, sq_high + rho * (sum_high * sum_high - sq_high)))
    return max(0.0, mid - spread_low), mid, mid + spread_high


class ModelStore:
    """Loads trained XGBoost artifacts and serves forecasts, explanations, inventory & alerts."""

    def __init__(self, artifacts_dir: Path | None = None, festivals_path: Path | None = None) -> None:
        self.artifacts_dir = artifacts_dir or settings.artifacts_dir
        self.festivals_path = festivals_path or settings.festivals_path

        self.models_loaded: bool = False
        self.point_model: xgb.XGBRegressor | None = None
        self.q10_model: xgb.XGBRegressor | None = None
        self.q50_model: xgb.XGBRegressor | None = None
        self.q90_model: xgb.XGBRegressor | None = None
        self.explainer: ShapExplainerService | None = None

        self.metrics: dict[str, Any] = {}
        self.snapshot_end: pd.Timestamp | None = None
        self._series_history: dict[tuple[int, int], pd.DataFrame] = {}
        self._inventory_map: dict[tuple[str, str], dict[str, Any]] = {}
        self._festivals: list[dict[str, Any]] = []

    def load(self) -> None:
        if self.models_loaded:
            return

        self._festivals = load_festivals(self.festivals_path)
        point_path = self.artifacts_dir / "xgb_point.json"
        q10_path = self.artifacts_dir / "xgb_q10.json"
        q50_path = self.artifacts_dir / "xgb_q50.json"
        q90_path = self.artifacts_dir / "xgb_q90.json"
        snap_path = self.artifacts_dir / "serving_snapshot.parquet"
        inv_path = self.artifacts_dir / "inventory_seed.json"
        metrics_path = self.artifacts_dir / "metrics.json"

        if not point_path.exists() or not snap_path.exists():
            raise FileNotFoundError(
                f"Model artifacts missing in {self.artifacts_dir}. Run `python -m ml.train` first."
            )

        self.point_model = xgb.XGBRegressor()
        self.point_model.load_model(str(point_path))
        self.q10_model = xgb.XGBRegressor()
        self.q10_model.load_model(str(q10_path))
        self.q50_model = xgb.XGBRegressor()
        self.q50_model.load_model(str(q50_path))
        self.q90_model = xgb.XGBRegressor()
        self.q90_model.load_model(str(q90_path))
        self.explainer = ShapExplainerService(self.point_model)

        snap = pd.read_parquet(snap_path)
        snap = snap.sort_values(["store_idx", "item_idx", "timestamp"], kind="mergesort")
        self.snapshot_end = pd.Timestamp(snap["timestamp"].max())

        # Index compact per-(store, item) trailing history for O(1) lookup
        for (s_idx, i_idx), grp in snap.groupby(["store_idx", "item_idx"], sort=False):
            self._series_history[(int(s_idx), int(i_idx))] = grp.tail(200).reset_index(drop=True)

        if inv_path.exists():
            with open(inv_path, "r", encoding="utf-8") as f:
                for rec in json.load(f):
                    self._inventory_map[(rec["store_id"], rec["item_id"])] = rec

        if metrics_path.exists():
            with open(metrics_path, "r", encoding="utf-8") as f:
                self.metrics = json.load(f)

        self.models_loaded = True

    def _festival_info_for_dates(self, dates: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str]]:
        unique_days = pd.date_range(dates.min().normalize(), dates.max().normalize(), freq="D")
        d_is_f, d_int, d_cat, d_names = _build_festival_matrices(unique_days, self._festivals)
        idx = ((dates.normalize() - unique_days[0]).days).to_numpy()
        return d_is_f[idx], d_int[idx], d_cat[idx], [d_names[i] for i in idx]

    def _build_future_features(
        self,
        store_id: str,
        item_id: str,
        horizon_hours: int = 24,
        rain_mm_override: float | None = None,
        temp_c_override: float | None = None,
        is_promo_override: bool | None = None,
    ) -> tuple[pd.DataFrame, np.ndarray, list[str | None]]:
        """Autoregressively build feature rows for the next `horizon_hours`."""
        self.load()
        if store_id not in STORE_BY_ID:
            raise KeyError(f"Unknown store_id: {store_id}")
        if item_id not in ITEM_BY_ID:
            raise KeyError(f"Unknown item_id: {item_id}")

        store = STORE_BY_ID[store_id]
        item = ITEM_BY_ID[item_id]
        cat_idx = CATEGORY_TO_IDX[item.category]

        hist = self._series_history[(store.store_idx, item.item_idx)]
        sales_buf = hist["units_sold"].to_numpy(dtype=np.float32).tolist()
        last_ts = pd.Timestamp(hist["timestamp"].iloc[-1])

        future_ts = pd.date_range(last_ts + pd.Timedelta(hours=1), periods=horizon_hours, freq="h")
        is_fest_arr, fest_int_arr, cat_lift_mat, fest_names = self._festival_info_for_dates(future_ts)

        # Anchor default weather to recent trailing hour profile
        base_temp = float(hist["temperature_c"].tail(24).mean()) if temp_c_override is None else float(temp_c_override)
        base_rain = 0.0 if rain_mm_override is None else max(0.0, float(rain_mm_override))
        is_promo_flag = int(is_promo_override) if is_promo_override is not None else int(hist["is_promo"].iloc[-1])
        is_dark = 1 if store.store_type == "dark_store" else 0

        rows: list[list[float]] = []
        meta_rows: list[dict[str, Any]] = []
        clean_fest_names: list[str | None] = []

        # Single-step feature construction using trailing historical lag values
        # For lag_1, we recursively populate with model point prediction on step h>0
        for h in range(horizon_hours):
            ts = future_ts[h]
            hour = int(ts.hour)
            dow = int(ts.day_of_week)
            dom = int(ts.day)
            month = int(ts.month)
            is_wknd = 1 if dow >= 5 else 0
            is_sal = 1 if (dom <= 5 or dom >= 28) else 0
            is_fest = int(is_fest_arr[h])
            f_int = float(fest_int_arr[h])
            f_lift = float(cat_lift_mat[h, cat_idx])
            f_name = fest_names[h] or None
            clean_fest_names.append(f_name)

            temp_c = round(base_temp + 3.2 * math.sin(2.0 * math.pi * (hour - 8) / 24.0), 1)
            rain_mm = round(base_rain, 1)
            is_rain = 1 if rain_mm >= 0.5 else 0

            n_buf = len(sales_buf)
            lag_1 = sales_buf[-1]
            lag_24 = sales_buf[-24] if n_buf >= 24 else sales_buf[0]
            lag_48 = sales_buf[-48] if n_buf >= 48 else lag_24
            lag_168 = sales_buf[-168] if n_buf >= 168 else lag_24
            r24 = float(np.mean(sales_buf[-24:]))
            rstd24 = float(np.std(sales_buf[-24:])) if n_buf >= 2 else 0.0
            r168 = float(np.mean(sales_buf[-168:]))

            feat = [
                float(store.store_idx),
                float(item.item_idx),
                float(cat_idx),
                float(is_dark),
                float(hour),
                math.sin(2.0 * math.pi * hour / 24.0),
                math.cos(2.0 * math.pi * hour / 24.0),
                float(dow),
                math.sin(2.0 * math.pi * dow / 7.0),
                math.cos(2.0 * math.pi * dow / 7.0),
                float(is_wknd),
                float(dom),
                float(month),
                float(is_sal),
                float(is_fest),
                f_int,
                f_lift,
                rain_mm,
                float(is_rain),
                temp_c,
                float(is_promo_flag),
                float(item.perishability_score),
                float(item.price_inr),
                float(lag_1),
                float(lag_24),
                float(lag_48),
                float(lag_168),
                r24,
                rstd24,
                r168,
            ]
            x_row = np.asarray(feat, dtype=np.float32).reshape(1, -1)
            pred_step = float(max(self.point_model.predict(x_row)[0], 0.0))
            if store.store_type == "kirana" and not (store.open_hour <= hour < store.close_hour):
                pred_step = 0.0
            sales_buf.append(pred_step)

            rows.append(feat)
            meta_rows.append(
                {
                    "timestamp": ts.isoformat(),
                    "hour": hour,
                    "is_festival": bool(is_fest),
                    "festival_name": f_name,
                    "rain_mm": rain_mm,
                    "temperature_c": temp_c,
                    "is_promo": bool(is_promo_flag),
                    "is_closed": bool(store.store_type == "kirana" and not (store.open_hour <= hour < store.close_hour)),
                }
            )

        X = np.asarray(rows, dtype=np.float32)
        return pd.DataFrame(meta_rows), X, clean_fest_names

    def forecast(
        self,
        store_id: str,
        item_id: str,
        horizon_hours: int = 24,
        rain_mm: float | None = None,
        is_promo: bool | None = None,
    ) -> dict[str, Any]:
        self.load()
        store = STORE_BY_ID[store_id]
        item = ITEM_BY_ID[item_id]
        meta_df, X, _ = self._build_future_features(
            store_id=store_id,
            item_id=item_id,
            horizon_hours=horizon_hours,
            rain_mm_override=rain_mm,
            is_promo_override=is_promo,
        )

        pt = np.maximum(self.point_model.predict(X), 0.0)
        q10 = np.maximum(self.q10_model.predict(X), 0.0)
        q50 = np.maximum(self.q50_model.predict(X), q10)
        q90 = np.maximum(self.q90_model.predict(X), q50)

        # Kirana shutters closed → zero demand
        closed = meta_df["is_closed"].to_numpy()
        pt = np.where(closed, 0.0, pt)
        q10 = np.where(closed, 0.0, q10)
        q50 = np.where(closed, 0.0, q50)
        q90 = np.where(closed, 0.0, q90)

        points: list[dict[str, Any]] = []
        for idx, row in enumerate(meta_df.itertuples(index=False)):
            points.append(
                {
                    "timestamp": row.timestamp,
                    "hour": int(row.hour),
                    "predicted": round(float(pt[idx]), 2),
                    "p10": round(float(q10[idx]), 2),
                    "p50": round(float(q50[idx]), 2),
                    "p90": round(float(q90[idx]), 2),
                    "is_festival": bool(row.is_festival),
                    "festival_name": row.festival_name,
                    "rain_mm": float(row.rain_mm),
                    "temperature_c": float(row.temperature_c),
                    "is_promo": bool(row.is_promo),
                }
            )

        total_pred = float(np.sum(pt))
        total_p10, total_p50, total_p90 = aggregate_quantile_bands(q10, q50, q90)

        # Cost-aware stock pick: perishables lean closer to P10–P50, shelf-stable closer to P90
        blend = max(0.15, min(0.88, 1.0 - item.perishability_score * 0.72))
        rec_stock = int(round(total_p10 + blend * (total_p90 - total_p10)))

        return {
            "store_id": store.store_id,
            "store_name": store.name,
            "city": store.city,
            "item_id": item.item_id,
            "item_name": item.name,
            "category": item.category,
            "unit": item.unit,
            "horizon_hours": horizon_hours,
            "total_predicted": round(total_pred, 1),
            "total_p10": round(total_p10, 1),
            "total_p50": round(total_p50, 1),
            "total_p90": round(total_p90, 1),
            "recommended_stock": max(0, rec_stock),
            "data_label": "SYNTHETIC",
            "model_version": "xgboost-quantile-v1",
            "points": points,
        }

    def explain(
        self,
        store_id: str,
        item_id: str,
        hour_offset: int = 12,
        rain_mm: float | None = None,
        is_promo: bool | None = None,
    ) -> dict[str, Any]:
        self.load()
        store = STORE_BY_ID[store_id]
        item = ITEM_BY_ID[item_id]
        horizon = max(1, min(hour_offset, 48))
        meta_df, X, fest_names = self._build_future_features(
            store_id=store_id,
            item_id=item_id,
            horizon_hours=horizon,
            rain_mm_override=rain_mm,
            is_promo_override=is_promo,
        )
        idx = horizon - 1
        x_row = X[idx : idx + 1]
        pred = float(max(self.point_model.predict(x_row)[0], 0.0))
        q10 = float(max(self.q10_model.predict(x_row)[0], 0.0))
        q50 = float(max(self.q50_model.predict(x_row)[0], q10))
        q90 = float(max(self.q90_model.predict(x_row)[0], q50))

        row_meta = meta_df.iloc[idx]
        ctx = {
            "store_name": store.name,
            "item_name": item.name,
            "category": item.category,
            "festival_name": fest_names[idx],
            "hour": int(row_meta["hour"]),
        }
        explained = self.explainer.explain_row(x_row, predicted_value=pred, context=ctx, top_k=8)
        return {
            "store_id": store.store_id,
            "store_name": store.name,
            "item_id": item.item_id,
            "item_name": item.name,
            "category": item.category,
            "timestamp": str(row_meta["timestamp"]),
            "p10": round(q10, 2),
            "p50": round(q50, 2),
            "p90": round(q90, 2),
            "data_label": "SYNTHETIC",
            **explained,
        }

    def _batch_next_24h_store_forecast(self, store_id: str) -> dict[str, tuple[float, float, float]]:
        """Fast vectorized 24h forecast across all 60 items for a store."""
        store = STORE_BY_ID[store_id]
        is_dark = 1 if store.store_type == "dark_store" else 0
        last_ts = self.snapshot_end
        future_ts = pd.date_range(last_ts + pd.Timedelta(hours=1), periods=24, freq="h")
        is_fest_arr, fest_int_arr, cat_lift_mat, _ = self._festival_info_for_dates(future_ts)

        rows: list[list[float]] = []
        closed_flags: list[bool] = []
        item_ids: list[str] = []

        for item in ITEMS:
            cat_idx = CATEGORY_TO_IDX[item.category]
            hist = self._series_history[(store.store_idx, item.item_idx)]
            sb = hist["units_sold"].to_numpy(dtype=np.float32)
            base_temp = float(hist["temperature_c"].tail(24).mean())
            is_promo_flag = int(hist["is_promo"].iloc[-1])
            r24 = float(np.mean(sb[-24:]))
            rstd24 = float(np.std(sb[-24:]))
            r168 = float(np.mean(sb[-168:]))

            for h in range(24):
                ts = future_ts[h]
                hour = int(ts.hour)
                dow = int(ts.day_of_week)
                dom = int(ts.day)
                month = int(ts.month)
                is_wknd = 1 if dow >= 5 else 0
                is_sal = 1 if (dom <= 5 or dom >= 28) else 0
                temp_c = base_temp + 3.2 * math.sin(2.0 * math.pi * (hour - 8) / 24.0)
                lag_1 = float(sb[-1]) if h == 0 else r24
                lag_24 = float(sb[-24 + h])
                lag_48 = float(sb[-48 + h])
                lag_168 = float(sb[-168 + h])

                rows.append(
                    [
                        float(store.store_idx),
                        float(item.item_idx),
                        float(cat_idx),
                        float(is_dark),
                        float(hour),
                        math.sin(2.0 * math.pi * hour / 24.0),
                        math.cos(2.0 * math.pi * hour / 24.0),
                        float(dow),
                        math.sin(2.0 * math.pi * dow / 7.0),
                        math.cos(2.0 * math.pi * dow / 7.0),
                        float(is_wknd),
                        float(dom),
                        float(month),
                        float(is_sal),
                        float(is_fest_arr[h]),
                        float(fest_int_arr[h]),
                        float(cat_lift_mat[h, cat_idx]),
                        0.0,
                        0.0,
                        temp_c,
                        float(is_promo_flag),
                        float(item.perishability_score),
                        float(item.price_inr),
                        lag_1,
                        lag_24,
                        lag_48,
                        lag_168,
                        r24,
                        rstd24,
                        r168,
                    ]
                )
                closed_flags.append(bool(store.store_type == "kirana" and not (store.open_hour <= hour < store.close_hour)))
                item_ids.append(item.item_id)

        X = np.asarray(rows, dtype=np.float32)
        closed = np.asarray(closed_flags, dtype=bool)
        pt = np.where(closed, 0.0, np.maximum(self.point_model.predict(X), 0.0))
        q10 = np.where(closed, 0.0, np.maximum(self.q10_model.predict(X), 0.0))
        q90 = np.where(closed, 0.0, np.maximum(self.q90_model.predict(X), q10))

        # Reshape (60, 24) and aggregate with variance-pooled quantile bands
        pt_mat = pt.reshape(len(ITEMS), 24)
        q10_mat = q10.reshape(len(ITEMS), 24)
        q50_mat = np.maximum(self.q50_model.predict(X), q10).reshape(len(ITEMS), 24)
        q50_mat = np.where(closed.reshape(len(ITEMS), 24), 0.0, q50_mat)
        q90_mat = np.maximum(q90.reshape(len(ITEMS), 24), q50_mat)
        out: dict[str, tuple[float, float, float]] = {}
        for idx in range(len(ITEMS)):
            dp10, _dp50, dp90 = aggregate_quantile_bands(q10_mat[idx], q50_mat[idx], q90_mat[idx])
            out[ITEMS[idx].item_id] = (float(np.sum(pt_mat[idx])), dp10, dp90)
        return out

    def get_inventory(self, store_id: str) -> dict[str, Any]:
        self.load()
        if store_id not in STORE_BY_ID:
            raise KeyError(f"Unknown store_id: {store_id}")
        store = STORE_BY_ID[store_id]
        fc_map = self._batch_next_24h_store_forecast(store_id)

        items_out: list[dict[str, Any]] = []
        counts = {"critical": 0, "low": 0, "healthy": 0, "overstock": 0}

        for item in ITEMS:
            inv = self._inventory_map.get((store_id, item.item_id), {"on_hand": 20, "reorder_point": 15, "par_level": 40, "avg_daily_units": 15.0})
            on_hand = int(inv["on_hand"])
            fc_pt, fc_p10, fc_p90 = fc_map[item.item_id]
            denom = max(fc_pt, 1.0)
            days_cover = on_hand / denom

            if days_cover < 0.5:
                status = "critical"
            elif days_cover < 1.0:
                status = "low"
            elif days_cover > 5.0:
                status = "overstock"
            else:
                status = "healthy"
            counts[status] += 1

            # Cost-aware target stock for next 24h
            blend = max(0.15, min(0.88, 1.0 - item.perishability_score * 0.72))
            target = fc_p10 + blend * (fc_p90 - fc_p10)
            suggested = max(0, int(round(max(target, inv["par_level"] * 0.65) - on_hand))) if status in {"critical", "low"} else 0

            items_out.append(
                {
                    "store_id": store.store_id,
                    "store_name": store.name,
                    "city": store.city,
                    "item_id": item.item_id,
                    "item_name": item.name,
                    "category": item.category,
                    "unit": item.unit,
                    "price_inr": item.price_inr,
                    "cost_inr": item.cost_inr,
                    "perishability_days": item.perishability_days,
                    "on_hand": on_hand,
                    "reorder_point": int(inv["reorder_point"]),
                    "par_level": int(inv["par_level"]),
                    "avg_daily_units": float(inv["avg_daily_units"]),
                    "forecast_next_24h": round(fc_pt, 1),
                    "forecast_p10_24h": round(fc_p10, 1),
                    "forecast_p90_24h": round(fc_p90, 1),
                    "days_of_cover": round(days_cover, 2),
                    "status": status,
                    "suggested_order_qty": suggested,
                }
            )

        status_rank = {"critical": 0, "low": 1, "overstock": 2, "healthy": 3}
        items_out.sort(key=lambda r: (status_rank[r["status"]], r["days_of_cover"]))
        return {
            "store_id": store_id,
            "total_skus": len(items_out),
            "critical_count": counts["critical"],
            "low_count": counts["low"],
            "healthy_count": counts["healthy"],
            "overstock_count": counts["overstock"],
            "items": items_out,
            "data_label": "SYNTHETIC",
        }

    def get_alerts(self, store_id: str | None = None, limit: int = 30) -> dict[str, Any]:
        self.load()
        target_stores = [STORE_BY_ID[store_id]] if store_id else STORES[:3]
        if store_id and store_id not in STORE_BY_ID:
            raise KeyError(f"Unknown store_id: {store_id}")

        alerts: list[dict[str, Any]] = []
        future_day = pd.date_range(self.snapshot_end + pd.Timedelta(hours=1), periods=24, freq="h")
        is_fest_arr, _, cat_lift_mat, fest_names = self._festival_info_for_dates(future_day)
        active_fest = next((n for n in fest_names if n), None)

        for store in target_stores:
            inv = self.get_inventory(store.store_id)
            for row in inv["items"]:
                if row["status"] == "critical":
                    hrs = round(row["days_of_cover"] * 24.0, 1)
                    alerts.append(
                        {
                            "alert_id": f"{store.store_id}-{row['item_id']}-so",
                            "store_id": store.store_id,
                            "store_name": store.name,
                            "item_id": row["item_id"],
                            "item_name": row["item_name"],
                            "category": row["category"],
                            "alert_type": "stockout_risk",
                            "severity": "high",
                            "on_hand": row["on_hand"],
                            "forecast_next_24h": row["forecast_next_24h"],
                            "hours_until_stockout": hrs,
                            "message": (
                                f"{row['item_name']} has ~{hrs:.0f}h of cover left "
                                f"({row['on_hand']} on hand vs {row['forecast_next_24h']:.0f} predicted next 24h)."
                            ),
                            "recommended_action": f"Order {max(row['suggested_order_qty'], 1)} {row['unit']} immediately.",
                        }
                    )
                elif row["status"] == "low":
                    hrs = round(row["days_of_cover"] * 24.0, 1)
                    alerts.append(
                        {
                            "alert_id": f"{store.store_id}-{row['item_id']}-low",
                            "store_id": store.store_id,
                            "store_name": store.name,
                            "item_id": row["item_id"],
                            "item_name": row["item_name"],
                            "category": row["category"],
                            "alert_type": "stockout_risk",
                            "severity": "medium",
                            "on_hand": row["on_hand"],
                            "forecast_next_24h": row["forecast_next_24h"],
                            "hours_until_stockout": hrs,
                            "message": (
                                f"{row['item_name']} will run low in ~{hrs:.0f}h "
                                f"({row['on_hand']} on hand vs {row['forecast_next_24h']:.0f} predicted)."
                            ),
                            "recommended_action": f"Add {max(row['suggested_order_qty'], 1)} {row['unit']} to tomorrow's restock.",
                        }
                    )
                elif row["status"] == "overstock" and row["perishability_days"] <= 14:
                    alerts.append(
                        {
                            "alert_id": f"{store.store_id}-{row['item_id']}-ov",
                            "store_id": store.store_id,
                            "store_name": store.name,
                            "item_id": row["item_id"],
                            "item_name": row["item_name"],
                            "category": row["category"],
                            "alert_type": "overstock",
                            "severity": "medium",
                            "on_hand": row["on_hand"],
                            "forecast_next_24h": row["forecast_next_24h"],
                            "hours_until_stockout": None,
                            "message": (
                                f"Perishable overstock: {row['item_name']} has {row['days_of_cover']:.1f} days of cover "
                                f"with only {row['perishability_days']}d shelf life."
                            ),
                            "recommended_action": "Pause reorders and run a 10–15% markdown promo.",
                        }
                    )
                if active_fest and np.any(is_fest_arr == 1):
                    ci = CATEGORY_TO_IDX[row["category"]]
                    peak_lift = float(np.max(cat_lift_mat[:, ci]))
                    if peak_lift >= 1.35:
                        alerts.append(
                            {
                                "alert_id": f"{store.store_id}-{row['item_id']}-fest",
                                "store_id": store.store_id,
                                "store_name": store.name,
                                "item_id": row["item_id"],
                                "item_name": row["item_name"],
                                "category": row["category"],
                                "alert_type": "festival_surge",
                                "severity": "low",
                                "on_hand": row["on_hand"],
                                "forecast_next_24h": row["forecast_next_24h"],
                                "hours_until_stockout": None,
                                "message": f"{active_fest} lifts {row['category']} demand by ~+{(peak_lift - 1.0) * 100:.0f}%.",
                                "recommended_action": "Review range forecast before placing bulk order.",
                            }
                        )

        sev_rank = {"high": 0, "medium": 1, "low": 2}
        alerts.sort(key=lambda a: (sev_rank[a["severity"]], a["hours_until_stockout"] or 999))
        trimmed = alerts[:limit]
        return {
            "store_id": store_id,
            "total_alerts": len(trimmed),
            "high_severity": sum(1 for a in trimmed if a["severity"] == "high"),
            "alerts": trimmed,
            "data_label": "SYNTHETIC",
        }
