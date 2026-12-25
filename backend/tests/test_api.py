"""Integration tests for QuickStock AI Milestone 1 FastAPI endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["models_loaded"] is True
    assert body["stores_count"] == 10
    assert body["items_count"] == 60
    assert body["data_label"] == "SYNTHETIC"


def test_catalog_endpoint(client: TestClient) -> None:
    resp = client.get("/meta/catalog")
    assert resp.status_code == 200
    body = resp.json()
    assert body["data_label"] == "SYNTHETIC"
    assert len(body["stores"]) == 10
    assert len(body["items"]) == 60


def test_forecast_endpoint_returns_ordered_quantiles(client: TestClient) -> None:
    resp = client.get("/forecast", params={"store_id": "STR01", "item_id": "SKU001", "horizon_hours": 24})
    assert resp.status_code == 200
    body = resp.json()
    assert body["data_label"] == "SYNTHETIC"
    assert len(body["points"]) == 24
    assert body["total_p10"] <= body["total_p50"] <= body["total_p90"]
    for pt in body["points"]:
        assert 0 <= pt["p10"] <= pt["p50"] <= pt["p90"]
        assert pt["predicted"] >= 0


def test_forecast_rain_lifts_noodles_and_lowers_ice_cream(client: TestClient) -> None:
    # SKU036 = Masala Noodles 70g (positive rain elasticity)
    dry_noodles = client.get("/forecast", params={"store_id": "STR02", "item_id": "SKU036", "rain_mm": 0.0}).json()
    wet_noodles = client.get("/forecast", params={"store_id": "STR02", "item_id": "SKU036", "rain_mm": 15.0}).json()
    assert wet_noodles["total_predicted"] > dry_noodles["total_predicted"]

    # SKU056 = Vanilla Tub 700ml (negative rain elasticity)
    dry_ice = client.get("/forecast", params={"store_id": "STR02", "item_id": "SKU056", "rain_mm": 0.0}).json()
    wet_ice = client.get("/forecast", params={"store_id": "STR02", "item_id": "SKU056", "rain_mm": 15.0}).json()
    assert wet_ice["total_predicted"] < dry_ice["total_predicted"]


def test_forecast_invalid_store_or_item_returns_404(client: TestClient) -> None:
    assert client.get("/forecast", params={"store_id": "BAD", "item_id": "SKU001"}).status_code == 404
    assert client.get("/forecast", params={"store_id": "STR01", "item_id": "BAD"}).status_code == 404


def test_explain_endpoint_returns_shap_and_plain_english(client: TestClient) -> None:
    resp = client.get("/explain", params={"store_id": "STR02", "item_id": "SKU006", "hour_offset": 12})
    assert resp.status_code == 200
    body = resp.json()
    assert body["data_label"] == "SYNTHETIC"
    assert len(body["contributions"]) >= 3
    assert len(body["reasons"]) >= 1
    assert isinstance(body["summary"], str) and len(body["summary"]) > 15
    assert body["p10"] <= body["p50"] <= body["p90"]


def test_inventory_and_alerts_endpoints(client: TestClient) -> None:
    inv_resp = client.get("/inventory", params={"store_id": "STR01"})
    assert inv_resp.status_code == 200
    inv = inv_resp.json()
    assert inv["total_skus"] == 60
    assert (inv["critical_count"] + inv["low_count"] + inv["healthy_count"] + inv["overstock_count"]) == 60

    alerts_resp = client.get("/alerts", params={"store_id": "STR01", "limit": 20})
    assert alerts_resp.status_code == 200
    alerts = alerts_resp.json()
    assert alerts["data_label"] == "SYNTHETIC"
    assert alerts["total_alerts"] <= 20
    assert len(alerts["alerts"]) == alerts["total_alerts"]
