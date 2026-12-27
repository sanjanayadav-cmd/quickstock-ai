"""End-to-end demo flow smoke test, production headers, /keep-alive, /stats, and ml.features tests."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from ml.features import (
    add_calendar_cyclical_features,
    build_lag_features_grouped,
    compute_metrics,
    pinball_loss,
)


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def test_keep_alive_and_security_headers(client: TestClient) -> None:
    resp = client.get("/keep-alive")
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
    assert "x-request-id" in resp.headers
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"


def test_end_to_end_demo_flow_and_privacy_stats(client: TestClient) -> None:
    before = client.get("/stats").json()["counters"]

    # 1. Track a visit
    tv = client.post("/stats/track", params={"event": "visits"})
    assert tv.status_code == 200

    # 2. One-click Demo Manager login
    demo = client.post("/auth/demo")
    assert demo.status_code == 200
    token = demo.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 3. Verify seeded orders exist (never empty on first start)
    orders = client.get("/orders/recent", params={"store_id": "STR01", "limit": 6}).json()
    assert orders["count"] >= 1

    # 4. Core forecast -> explain -> alerts -> restock -> what-if -> Monte Carlo -> Gut vs AI
    assert client.get("/forecast", params={"store_id": "STR01", "item_id": "SKU001"}).status_code == 200
    assert client.get("/explain", params={"store_id": "STR01", "item_id": "SKU001"}).status_code == 200
    assert client.get("/alerts", params={"store_id": "STR01"}).status_code == 200
    assert client.get("/restock-plan", params={"store_id": "STR01"}).status_code == 200
    assert client.post("/what-if", json={"store_id": "STR01", "item_id": "SKU001", "rain_mm": 10}).status_code == 200
    assert client.post("/monte-carlo", json={"store_id": "STR01", "item_id": "SKU001", "n_sims": 500}).status_code == 200
    assert client.get("/gut-vs-ai").status_code == 200

    # 5. Ask Copilot & execute a tool directly
    cp = client.post("/copilot/chat", json={"message": "Why will milk run out tomorrow?", "store_id": "STR01"})
    assert cp.status_code == 200
    assert len(cp.json()["based_on"]) >= 1

    tx = client.post("/tools/execute", headers=headers, json={"name": "get_gut_vs_ai", "arguments": {}})
    assert tx.status_code == 200

    # 6. Verify privacy-friendly aggregate counters incremented
    after = client.get("/stats").json()["counters"]
    assert after["visits"] >= before["visits"] + 1
    assert after["demo_logins"] >= before["demo_logins"] + 1
    assert after["copilot_questions"] >= before["copilot_questions"] + 1


def test_ml_features_cyclical_lags_and_metrics() -> None:
    ts = pd.date_range("2026-12-01", periods=30, freq="h")
    df = pd.DataFrame(
        {
            "timestamp": ts,
            "store_idx": 0,
            "item_idx": 0,
            "hour": ts.hour,
            "day_of_week": ts.day_of_week,
            "units_sold": np.arange(30, dtype=np.float32),
        }
    )
    cyc = add_calendar_cyclical_features(df)
    assert "hour_sin" in cyc and "hour_cos" in cyc
    assert np.isclose(cyc["hour_sin"].iloc[0] ** 2 + cyc["hour_cos"].iloc[0] ** 2, 1.0, atol=1e-5)

    lagged = build_lag_features_grouped(cyc, target_col="units_sold", sort=True)
    # Strict shift prevents leakage: row 10's lag_1 must equal row 9's actual
    assert lagged["lag_1"].iloc[10] == 9.0
    assert lagged["rolling_mean_24"].iloc[10] < 10.0

    m = compute_metrics(np.array([0.0, 2.0, 4.0]), np.array([0.5, 2.0, 3.0]), mape_threshold=1.0)
    assert m["mape_n"] == 2
    assert m["wape_pct"] > 0
    assert pinball_loss(np.array([10.0]), np.array([8.0]), 0.9) > pinball_loss(np.array([10.0]), np.array([8.0]), 0.1)
