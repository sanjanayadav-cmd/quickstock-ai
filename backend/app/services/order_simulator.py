"""Live order simulator so the QuickStock AI dashboard always feels alive."""

from __future__ import annotations

import random
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db import OrderEvent
from app.services.model_store import ModelStore
from ml.catalog import ITEM_BY_ID, ITEMS, STORE_BY_ID, STORES

CHANNELS = ["walk_in", "quick_delivery", "phone_order", "whatsapp_order"]


def simulate_orders(
    db: Session,
    model_store: ModelStore,
    store_id: str | None = None,
    count: int = 5,
    seed: int | None = None,
) -> list[dict[str, Any]]:
    """Generate realistic synthetic orders, persist to DB, and gently update in-memory stock."""
    rng = random.Random(seed)
    target_stores = [STORE_BY_ID[store_id]] if store_id and store_id in STORE_BY_ID else STORES
    weights = [it.base_hourly_demand for it in ITEMS]
    created: list[dict[str, Any]] = []

    for _ in range(max(1, min(count, 50))):
        store = rng.choice(target_stores)
        item = rng.choices(ITEMS, weights=weights, k=1)[0]
        qty = rng.randint(1, 5 if item.base_hourly_demand >= 2.5 else 3)
        rev = round(qty * item.price_inr, 2)
        channel = rng.choices(
            CHANNELS,
            weights=[0.30, 0.50, 0.12, 0.08] if store.store_type == "dark_store" else [0.65, 0.15, 0.12, 0.08],
            k=1,
        )[0]
        now = datetime.now(timezone.utc)
        ev = OrderEvent(
            store_id=store.store_id,
            item_id=item.item_id,
            item_name=item.name,
            category=item.category,
            quantity=qty,
            revenue_inr=rev,
            channel=channel,
            created_at=now,
        )
        db.add(ev)

        # Decrement in-memory stock gently (floor at 0 so demo never goes negative)
        inv = model_store._inventory_map.get((store.store_id, item.item_id))
        if inv is not None:
            inv["on_hand"] = max(0, int(inv["on_hand"]) - qty)

        created.append(
            {
                "store_id": store.store_id,
                "store_name": store.name,
                "city": store.city,
                "item_id": item.item_id,
                "item_name": item.name,
                "category": item.category,
                "quantity": qty,
                "unit": item.unit,
                "revenue_inr": rev,
                "channel": channel,
                "timestamp": now.isoformat(),
                "data_label": "SYNTHETIC",
            }
        )

    db.commit()
    return created


def get_recent_orders(
    db: Session,
    store_id: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """Fetch recent simulated orders from DB."""
    stmt = select(OrderEvent).order_by(desc(OrderEvent.id)).limit(max(1, min(limit, 100)))
    if store_id:
        stmt = select(OrderEvent).where(OrderEvent.store_id == store_id).order_by(desc(OrderEvent.id)).limit(max(1, min(limit, 100)))
    rows = db.scalars(stmt).all()
    items = []
    total_rev = 0.0
    for r in rows:
        store = STORE_BY_ID.get(r.store_id)
        item = ITEM_BY_ID.get(r.item_id)
        total_rev += r.revenue_inr
        items.append(
            {
                "id": r.id,
                "store_id": r.store_id,
                "store_name": store.name if store else r.store_id,
                "city": store.city if store else "",
                "item_id": r.item_id,
                "item_name": r.item_name,
                "category": r.category,
                "quantity": r.quantity,
                "unit": item.unit if item else "unit",
                "revenue_inr": round(r.revenue_inr, 2),
                "channel": r.channel,
                "timestamp": r.created_at.isoformat(),
                "data_label": "SYNTHETIC",
            }
        )
    return {
        "store_id": store_id,
        "count": len(items),
        "total_revenue_inr": round(total_rev, 2),
        "orders": items,
        "data_label": "SYNTHETIC",
    }
