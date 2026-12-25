"""What-If Scenario Engine: demand change, rain, supplier delay, and festival toggle."""

from __future__ import annotations

from typing import Any

from app.services.model_store import ModelStore
from app.services.restock_planner import compute_critical_ratio
from ml.catalog import ITEM_BY_ID, STORE_BY_ID

# Representative category festival lifts for user-toggled festival scenarios
_FESTIVAL_TOGGLE_LIFTS: dict[str, float] = {
    "sweets": 1.85,
    "puja": 2.10,
    "snacks": 1.55,
    "beverages": 1.40,
    "dairy": 1.15,
    "household": 1.35,
    "personal_care": 1.15,
    "staples": 1.10,
    "bakery": 0.90,
    "fresh_produce": 0.85,
    "instant_food": 0.80,
    "ice_cream": 0.92,
}


def run_what_if_scenario(
    model_store: ModelStore,
    store_id: str = "STR01",
    item_id: str = "SKU001",
    demand_change_pct: float = 0.0,
    rain_mm: float = 0.0,
    supplier_delay_hours: int = 0,
    festival_toggle: bool = False,
    is_promo: bool | None = None,
) -> dict[str, Any]:
    """Compare baseline vs what-if forecast and compute stockout risk impact."""
    if store_id not in STORE_BY_ID:
        raise KeyError(f"Unknown store_id: {store_id}")
    if item_id not in ITEM_BY_ID:
        raise KeyError(f"Unknown item_id: {item_id}")

    store = STORE_BY_ID[store_id]
    item = ITEM_BY_ID[item_id]

    baseline = model_store.forecast(store_id=store_id, item_id=item_id, horizon_hours=24, rain_mm=0.0, is_promo=False)
    # Run the actual XGBoost model with rain & promo overrides
    scenario_raw = model_store.forecast(
        store_id=store_id,
        item_id=item_id,
        horizon_hours=24,
        rain_mm=max(0.0, rain_mm),
        is_promo=is_promo,
    )

    # Apply explicit demand % and festival toggle multipliers cleanly
    demand_mult = max(0.2, 1.0 + demand_change_pct / 100.0)
    fest_mult = _FESTIVAL_TOGGLE_LIFTS.get(item.category, 1.15) if festival_toggle else 1.0
    # Supplier delay extends the coverage window needed before next delivery arrives
    delay_factor = 1.0 + max(0, min(supplier_delay_hours, 72)) / 24.0

    comb_mult = demand_mult * fest_mult
    sc_pred = round(scenario_raw["total_predicted"] * comb_mult, 1)
    sc_p10 = round(scenario_raw["total_p10"] * comb_mult, 1)
    sc_p50 = round(scenario_raw["total_p50"] * comb_mult, 1)
    sc_p90 = round(scenario_raw["total_p90"] * comb_mult, 1)

    # Required cover including supplier delay
    req_pred = round(sc_pred * delay_factor, 1)
    req_p10 = round(sc_p10 * delay_factor, 1)
    req_p90 = round(sc_p90 * delay_factor, 1)

    inv = model_store._inventory_map.get((store_id, item_id), {"on_hand": 20})
    on_hand = int(inv["on_hand"])

    cr, cu, co = compute_critical_ratio(item.cost_inr, item.price_inr, item.stockout_cost_inr, item.perishability_days)
    frac = min(max((cr - 0.10) / 0.80, 0.0), 1.0)
    base_rec = int(round(baseline["total_p10"] + frac * (baseline["total_p90"] - baseline["total_p10"])))
    sc_rec = int(round(req_p10 + frac * (req_p90 - req_p10)))

    delta_units = round(sc_pred - baseline["total_predicted"], 1)
    delta_pct = round((delta_units / max(baseline["total_predicted"], 0.1)) * 100.0, 1)

    base_gap = max(0.0, baseline["total_predicted"] - on_hand)
    sc_gap = max(0.0, req_pred - on_hand)
    base_risk_inr = round(base_gap * cu, 2)
    sc_risk_inr = round(sc_gap * cu, 2)

    hourly_comparison = []
    for bp, sp in zip(baseline["points"], scenario_raw["points"]):
        hourly_comparison.append(
            {
                "timestamp": bp["timestamp"],
                "hour": bp["hour"],
                "baseline_predicted": bp["predicted"],
                "scenario_predicted": round(sp["predicted"] * comb_mult, 2),
                "scenario_p10": round(sp["p10"] * comb_mult, 2),
                "scenario_p90": round(sp["p90"] * comb_mult, 2),
            }
        )

    summary_parts = [f"Demand shifts by {delta_pct:+.1f}% ({delta_units:+.1f} units/24h)"]
    if rain_mm >= 0.5:
        summary_parts.append(f"rain {rain_mm:.0f} mm/hr applied via XGBoost")
    if festival_toggle:
        summary_parts.append(f"festival lift ×{fest_mult:.2f} for {item.category}")
    if supplier_delay_hours > 0:
        summary_parts.append(f"+{supplier_delay_hours}h supplier delay requires {delay_factor:.2f}× cover")

    return {
        "store_id": store.store_id,
        "store_name": store.name,
        "item_id": item.item_id,
        "item_name": item.name,
        "category": item.category,
        "unit": item.unit,
        "on_hand": on_hand,
        "inputs": {
            "demand_change_pct": demand_change_pct,
            "rain_mm": rain_mm,
            "supplier_delay_hours": supplier_delay_hours,
            "festival_toggle": festival_toggle,
            "is_promo": is_promo,
        },
        "baseline": {
            "total_predicted": baseline["total_predicted"],
            "total_p10": baseline["total_p10"],
            "total_p50": baseline["total_p50"],
            "total_p90": baseline["total_p90"],
            "recommended_stock": base_rec,
            "shortfall_units": round(base_gap, 1),
            "stockout_risk_inr": base_risk_inr,
        },
        "scenario": {
            "total_predicted_24h": sc_pred,
            "total_p10_24h": sc_p10,
            "total_p50_24h": sc_p50,
            "total_p90_24h": sc_p90,
            "required_cover_units": req_pred,
            "recommended_stock": sc_rec,
            "shortfall_units": round(sc_gap, 1),
            "stockout_risk_inr": sc_risk_inr,
        },
        "delta_units_24h": delta_units,
        "delta_pct": delta_pct,
        "extra_units_to_order": max(0, sc_rec - on_hand) - max(0, base_rec - on_hand),
        "summary": "; ".join(summary_parts) + ".",
        "hourly": hourly_comparison,
        "data_label": "SYNTHETIC",
    }
