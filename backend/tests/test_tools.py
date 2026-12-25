"""Tests for typed Copilot tool registry and JSON schemas."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def test_tools_schema_exposes_all_core_tools(client: TestClient) -> None:
    resp = client.get("/tools/schema")
    assert resp.status_code == 200
    body = resp.json()
    names = {t["function"]["name"] for t in body["tools"]}
    expected = {
        "get_forecast",
        "explain_forecast",
        "get_inventory",
        "get_alerts",
        "create_restock_plan",
        "run_what_if",
        "run_monte_carlo",
        "get_gut_vs_ai",
    }
    assert expected.issubset(names)
    for tool in body["tools"]:
        assert tool["type"] == "function"
        assert "description" in tool["function"]
        assert tool["function"]["parameters"]["type"] == "object"


def test_tools_execute_requires_auth_and_runs_cleanly(client: TestClient) -> None:
    unauth = client.post("/tools/execute", json={"name": "get_gut_vs_ai", "arguments": {}})
    assert unauth.status_code == 401

    tok = client.post("/auth/demo").json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    res = client.post("/tools/execute", headers=headers, json={"name": "get_gut_vs_ai", "arguments": {}})
    assert res.status_code == 200
    out = res.json()["output"]
    assert out["data_label"] == "SYNTHETIC"
    assert "money_saved_inr" in out["overall"]

    res_mc = client.post(
        "/tools/execute",
        headers=headers,
        json={"name": "run_monte_carlo", "arguments": {"store_id": "STR01", "item_id": "SKU011", "n_sims": 500}},
    )
    assert res_mc.status_code == 200
    assert res_mc.json()["output"]["n_simulations"] == 500

    unknown = client.post("/tools/execute", headers=headers, json={"name": "hack_db", "arguments": {}})
    assert unknown.status_code == 404
