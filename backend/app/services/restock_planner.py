"""Cost-aware Newsvendor restock planner ranked by financial risk (INR at risk).

Key domain rule:
- Perishable, low-margin items (e.g. Milk, 2-day shelf life) face high spoilage cost (Co)
  relative to margin loss (Cu) -> low critical ratio -> order near the LOWER end of [P10, P90].
- Shelf-stable, high-margin items (e.g. Chips, 120-day shelf life) face tiny spoilage cost
  relative to lost sales -> high critical ratio -> order near the UPPER end of [P10, P90].
"""

from __future__ import annotations

from typing import Any

from app.services.model_store import ModelStore
from ml.catalog import ITEM_BY_ID, STORE_BY_ID


def compute_critical_ratio(cost_inr: float, price_inr: float, stockout_cost_inr: float, perishability_days: int) -> tuple[float, float, float]:
    """Return (critical_ratio, understock_cost_cu, overstock_cost_co)."""
    margin = max(price_inr - cost_inr, 1.0)
    cu = max(stockout_cost_inr, margin)

    # Effective daily spoilage fraction: 1-day item loses ~85% of cost; 365-day item loses ~2% holding cost
    if perishability_days <= 2:
        spoilage_frac = 0.85
    elif perishability_days <= 4:
        spoilage_frac = 0.60
    elif perishability_days <= 14:
        spoilage_frac = 0.30
    elif perishability_days <= 60:
        spoilage_frac = 0.12
    else:
        spoilage_frac = 0.03
    co = max(cost_inr * spoilage_frac, 0.5)
    cr = cu / (cu + co)
    return round(min(max(cr, 0.12), 0.92), 3), round(cu, 2), round(co, 2)


def generate_restock_plan(
    model_store: ModelStore,
    store_id: str = "STR01",
    budget_inr: float | None = None,
    max_items: int = 25,
    only_needed: bool = False,
) -> dict[str, Any]:
    """Build a prioritized, cost-aware restock plan ranked by INR financial risk."""
    if store_id not in STORE_BY_ID:
        raise KeyError(f"Unknown store_id: {store_id}")
    store = STORE_BY_ID[store_id]
    inv = model_store.get_inventory(store_id)

    plan_items: list[dict[str, Any]] = []
    for row in inv["items"]:
        item = ITEM_BY_ID[row["item_id"]]
        cr, cu, co = compute_critical_ratio(
            cost_inr=item.cost_inr,
            price_inr=item.price_inr,
            stockout_cost_inr=item.stockout_cost_inr,
            perishability_days=item.perishability_days,
        )

        # Map critical ratio onto the [P10, P90] quantile band (0.10 -> P10, 0.90 -> P90)
        p10 = float(row["forecast_p10_24h"])
        p90 = float(row["forecast_p90_24h"])
        frac = min(max((cr - 0.10) / 0.80, 0.0), 1.0)
        target_stock = p10 + frac * (p90 - p10)

        on_hand = int(row["on_hand"])
        order_qty = max(0, int(round(target_stock - on_hand)))

        # Estimate financial risk if shopkeeper takes NO action tomorrow
        expected_shortage = max(0.0, float(row["forecast_next_24h"]) - on_hand)
        expected_excess = max(0.0, on_hand - float(row["forecast_next_24h"]))
        stockout_risk_inr = expected_shortage * cu
        waste_risk_inr = expected_excess * co
        risk_inr = round(stockout_risk_inr + waste_risk_inr, 2)

        if only_needed and order_qty == 0:
            continue

        if cr <= 0.38:
            strategy = "Conservative (low end — high spoilage risk)"
        elif cr >= 0.72:
            strategy = "Buffer up (high end — shelf-stable, high margin)"
        else:
            strategy = "Balanced (mid range)"

        priority = "urgent" if stockout_risk_inr >= 400 or row["status"] == "critical" else (
            "recommended" if order_qty > 0 else ("watch_overstock" if waste_risk_inr >= 250 else "hold")
        )

        plan_items.append(
            {
                "item_id": item.item_id,
                "item_name": item.name,
                "category": item.category,
                "unit": item.unit,
                "on_hand": on_hand,
                "forecast_p10": round(p10, 1),
                "forecast_mid": round(float(row["forecast_next_24h"]), 1),
                "forecast_p90": round(p90, 1),
                "perishability_days": item.perishability_days,
                "unit_cost_inr": item.cost_inr,
                "unit_margin_inr": round(item.price_inr - item.cost_inr, 2),
                "stockout_cost_cu_inr": cu,
                "overstock_cost_co_inr": co,
                "critical_ratio": cr,
                "range_strategy": strategy,
                "target_stock": int(round(target_stock)),
                "order_qty": order_qty,
                "order_cost_inr": round(order_qty * item.cost_inr, 2),
                "stockout_risk_inr": round(stockout_risk_inr, 2),
                "waste_risk_inr": round(waste_risk_inr, 2),
                "total_risk_inr": risk_inr,
                "priority": priority,
            }
        )

    # Sort strictly by highest INR risk first
    plan_items.sort(key=lambda r: (r["total_risk_inr"], r["order_cost_inr"]), reverse=True)

    # Optional budget filter (greedy by risk-to-cost efficiency among positive orders)
    skipped_for_budget = 0
    selected: list[dict[str, Any]] = []
    spend = 0.0
    if budget_inr is not None and budget_inr > 0:
        for entry in plan_items:
            if entry["order_qty"] == 0:
                selected.append(entry)
            elif spend + entry["order_cost_inr"] <= budget_inr:
                spend += entry["order_cost_inr"]
                selected.append(entry)
            else:
                skipped_for_budget += 1
    else:
        selected = plan_items
        spend = sum(e["order_cost_inr"] for e in selected)

    trimmed = selected[:max_items]
    total_units = sum(e["order_qty"] for e in trimmed)
    total_risk = round(sum(e["total_risk_inr"] for e in trimmed), 2)
    skip_items = [e for e in plan_items if e["order_qty"] == 0 and e["waste_risk_inr"] > 0][:5]

    return {
        "store_id": store.store_id,
        "store_name": store.name,
        "city": store.city,
        "budget_inr": budget_inr,
        "total_order_units": total_units,
        "total_order_cost_inr": round(spend, 2),
        "total_risk_addressed_inr": total_risk,
        "urgent_count": sum(1 for e in trimmed if e["priority"] == "urgent"),
        "skipped_for_budget_count": skipped_for_budget,
        "items_to_skip_today": [
            {"item_id": e["item_id"], "item_name": e["item_name"], "on_hand": e["on_hand"], "waste_risk_inr": e["waste_risk_inr"]}
            for e in skip_items
        ],
        "items": trimmed,
        "methodology": "Newsvendor critical ratio CR = Cu/(Cu+Co) mapped across XGBoost P10–P90 quantile range.",
        "data_label": "SYNTHETIC",
    }
