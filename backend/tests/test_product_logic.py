"""Tests for Milestone 2 product logic: restock, what-if, Monte Carlo, orders, CSV upload."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.csv_forecaster import auto_map_columns
from app.services.restock_planner import compute_critical_ratio


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def test_critical_ratio_milk_lower_than_chips() -> None:
    # Full Cream Milk: cost 30, price 34, perishability 2 days
    cr_milk, _, _ = compute_critical_ratio(cost_inr=30, price_inr=34, stockout_cost_inr=6.4, perishability_days=2)
    # Masala Chips: cost 21, price 30, perishability 120 days
    cr_chips, _, _ = compute_critical_ratio(cost_inr=21, price_inr=30, stockout_cost_inr=12.15, perishability_days=120)
    assert cr_milk < 0.35, f"Milk should be conservative, got CR={cr_milk}"
    assert cr_chips > 0.80, f"Chips should buffer up, got CR={cr_chips}"
    assert cr_milk < cr_chips


def test_restock_plan_ranked_by_risk_and_budget_filter(client: TestClient) -> None:
    resp = client.get("/restock-plan", params={"store_id": "STR01", "max_items": 20})
    assert resp.status_code == 200
    body = resp.json()
    assert body["data_label"] == "SYNTHETIC"
    assert len(body["items"]) == 20
    risks = [it["total_risk_inr"] for it in body["items"]]
    assert risks == sorted(risks, reverse=True)

    budgeted = client.get("/restock-plan", params={"store_id": "STR01", "budget_inr": 2500}).json()
    assert budgeted["total_order_cost_inr"] <= 2500.01


def test_what_if_scenario_handles_demand_festival_and_supplier_delay(client: TestClient) -> None:
    base = client.post(
        "/what-if",
        json={"store_id": "STR02", "item_id": "SKU006", "demand_change_pct": 0, "festival_toggle": False},
    ).json()
    surge = client.post(
        "/what-if",
        json={
            "store_id": "STR02",
            "item_id": "SKU006",
            "demand_change_pct": 25,
            "festival_toggle": True,
            "supplier_delay_hours": 12,
        },
    ).json()
    assert surge["scenario"]["total_predicted_24h"] > base["scenario"]["total_predicted_24h"]
    assert surge["scenario"]["required_cover_units"] > surge["scenario"]["total_predicted_24h"]
    assert len(surge["hourly"]) == 24


def test_monte_carlo_simulation_returns_probabilities_and_histogram(client: TestClient) -> None:
    resp = client.post(
        "/monte-carlo",
        json={"store_id": "STR01", "item_id": "SKU001", "n_sims": 1000},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["n_simulations"] == 1000
    assert 0 <= body["current_evaluation"]["stockout_probability_pct"] <= 100
    assert len(body["stock_curve"]) >= 5
    # Higher stock levels should have non-increasing stockout probability
    probs = [pt["stockout_probability_pct"] for pt in body["stock_curve"]]
    for prev, nxt in zip(probs, probs[1:]):
        assert nxt <= prev + 0.2
    assert sum(b["count"] for b in body["histogram"]) == 1000


def test_order_simulator_creates_and_lists_orders(client: TestClient) -> None:
    sim = client.post("/orders/simulate", params={"store_id": "STR01", "count": 4})
    assert sim.status_code == 200
    assert sim.json()["created_count"] == 4

    recent = client.get("/orders/recent", params={"store_id": "STR01", "limit": 10})
    assert recent.status_code == 200
    assert recent.json()["count"] >= 4
    assert recent.json()["total_revenue_inr"] > 0


def test_auto_map_columns_variants() -> None:
    mapping = auto_map_columns(["Order Date", "Product Name", "Units Sold", "Outlet", "MRP"])
    assert mapping["date"] == "Order Date"
    assert mapping["item"] == "Product Name"
    assert mapping["sales"] == "Units Sold"
    assert mapping["store"] == "Outlet"
    assert mapping["price"] == "MRP"


def test_csv_upload_forecast_endpoint(client: TestClient) -> None:
    csv_text = (
        "sale_date,product,qty\n"
        "2026-12-01,Milk 500ml,42\n"
        "2026-12-02,Milk 500ml,48\n"
        "2026-12-03,Milk 500ml,45\n"
        "2026-12-04,Milk 500ml,51\n"
        "2026-12-05,Milk 500ml,60\n"
        "2026-12-06,Milk 500ml,62\n"
        "2026-12-07,Milk 500ml,44\n"
        "2026-12-01,Chips 90g,25\n"
        "2026-12-02,Chips 90g,29\n"
        "2026-12-03,Chips 90g,27\n"
    )
    resp = client.post(
        "/upload-forecast?horizon_days=5",
        files={"file": ("shop_sales.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["data_label"] == "USER_UPLOADED"
    assert body["auto_mapping"]["date"] == "sale_date"
    assert body["auto_mapping"]["sales"] == "qty"
    assert body["items_forecasted"] == 2
    assert len(body["primary_item_preview"]) == 5


def test_csv_upload_rejects_non_csv_and_missing_columns(client: TestClient) -> None:
    bad_ext = client.post(
        "/upload-forecast",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_ext.status_code == 400

    bad_cols = client.post(
        "/upload-forecast",
        files={"file": ("bad.csv", b"foo,bar\n1,2\n3,4\n", "text/csv")},
    )
    assert bad_cols.status_code == 422
