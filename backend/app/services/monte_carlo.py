""""Simulate Tomorrow 1,000 Times" — Monte Carlo stockout & profit simulator.

Calibrates a two-piece (split) normal distribution directly to each SKU's XGBoost
[P10, P50, P90] quantile predictions (z_90 = 1.28155), then samples N=1,000 demand
outcomes in vectorized NumPy to evaluate stockout probability, expected waste, and
expected net profit across candidate stock levels.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from app.services.model_store import ModelStore
from app.services.restock_planner import compute_critical_ratio
from ml.catalog import ITEM_BY_ID, STORE_BY_ID

Z_90 = 1.2815515655446004


def _sample_split_normal(
    p10: float,
    p50: float,
    p90: float,
    n_sims: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Draw n_sims non-negative demand samples matching the asymmetric [P10, P50, P90] quantiles."""
    sigma_low = max((p50 - p10) / Z_90, max(p50 * 0.05, 0.5))
    sigma_high = max((p90 - p50) / Z_90, max(p50 * 0.05, 0.5))
    z = rng.standard_normal(n_sims)
    samples = np.where(z < 0, p50 + z * sigma_low, p50 + z * sigma_high)
    return np.maximum(np.rint(samples), 0.0)


def run_monte_carlo(
    model_store: ModelStore,
    store_id: str = "STR01",
    item_id: str = "SKU001",
    n_sims: int = 1000,
    stock_level: int | None = None,
    seed: int = 42,
) -> dict[str, Any]:
    """Simulate tomorrow's demand `n_sims` times and return risk curve across stock levels."""
    if store_id not in STORE_BY_ID:
        raise KeyError(f"Unknown store_id: {store_id}")
    if item_id not in ITEM_BY_ID:
        raise KeyError(f"Unknown item_id: {item_id}")

    store = STORE_BY_ID[store_id]
    item = ITEM_BY_ID[item_id]
    fc = model_store.forecast(store_id=store_id, item_id=item_id, horizon_hours=24)

    p10 = float(fc["total_p10"])
    p50 = float(fc["total_p50"])
    p90 = float(fc["total_p90"])
    inv = model_store._inventory_map.get((store_id, item_id), {"on_hand": int(round(p50))})
    on_hand = int(inv["on_hand"])
    evaluated_stock = int(stock_level) if stock_level is not None else on_hand

    cr, cu, co = compute_critical_ratio(item.cost_inr, item.price_inr, item.stockout_cost_inr, item.perishability_days)
    margin = max(item.price_inr - item.cost_inr, 1.0)

    rng = np.random.default_rng(seed)
    n = max(100, min(int(n_sims), 10000))
    demands = _sample_split_normal(p10, p50, p90, n, rng)

    def _eval_level(q: int) -> dict[str, Any]:
        sold = np.minimum(demands, q)
        shortage = np.maximum(demands - q, 0.0)
        leftover = np.maximum(q - demands, 0.0)
        stockout_prob = float(np.mean(demands > q) * 100.0)
        expected_waste_units = float(np.mean(leftover))
        expected_shortage_units = float(np.mean(shortage))
        # Net expected daily profit = margin * sold - spoilage_cost * leftover - churn_penalty * shortage
        churn_penalty = max(cu - margin, 0.0)
        exp_profit = float(np.mean(sold * margin - leftover * co - shortage * churn_penalty))
        service_level = float(100.0 - stockout_prob)
        return {
            "stock_level": int(q),
            "stockout_probability_pct": round(stockout_prob, 1),
            "service_level_pct": round(service_level, 1),
            "expected_sold_units": round(float(np.mean(sold)), 1),
            "expected_shortage_units": round(expected_shortage_units, 1),
            "expected_waste_units": round(expected_waste_units, 1),
            "expected_waste_inr": round(expected_waste_units * co, 2),
            "expected_profit_inr": round(exp_profit, 2),
        }

    # Build a clean 9-point risk curve spanning below P10 to above P90
    low_q = max(0, int(round(min(p10 * 0.75, on_hand * 0.8))))
    high_q = max(low_q + 8, int(round(max(p90 * 1.15, p50 * 1.35))))
    levels = sorted({int(round(v)) for v in np.linspace(low_q, high_q, 9)})
    curve = [_eval_level(q) for q in levels]

    # Pick optimal profit-maximizing stock level from finer grid
    fine_grid = sorted({int(round(v)) for v in np.linspace(max(0, int(p10 * 0.7)), max(1, int(p90 * 1.2)), 25)})
    optimal = max((_eval_level(q) for q in fine_grid), key=lambda r: r["expected_profit_inr"])
    current = _eval_level(evaluated_stock)

    # Compact histogram of simulated demands (12 bins) for UI visualization
    counts, edges = np.histogram(demands, bins=12)
    histogram = [
        {
            "bin_start": round(float(edges[i]), 1),
            "bin_end": round(float(edges[i + 1]), 1),
            "label": f"{int(round(edges[i]))}–{int(round(edges[i + 1]))}",
            "count": int(counts[i]),
            "pct": round(float(counts[i] / n * 100.0), 1),
        }
        for i in range(len(counts))
    ]

    return {
        "store_id": store.store_id,
        "store_name": store.name,
        "item_id": item.item_id,
        "item_name": item.name,
        "category": item.category,
        "unit": item.unit,
        "n_simulations": n,
        "on_hand": on_hand,
        "evaluated_stock_level": evaluated_stock,
        "forecast_p10": round(p10, 1),
        "forecast_p50": round(p50, 1),
        "forecast_p90": round(p90, 1),
        "critical_ratio": cr,
        "current_evaluation": current,
        "optimal_stock": optimal,
        "simulated_mean": round(float(np.mean(demands)), 1),
        "simulated_std": round(float(np.std(demands)), 1),
        "stock_curve": curve,
        "histogram": histogram,
        "data_label": "SYNTHETIC",
    }
