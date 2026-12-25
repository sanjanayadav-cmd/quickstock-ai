"""Tests for JWT authentication, roles, and one-click Demo Manager login."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def test_demo_login_and_me(client: TestClient) -> None:
    resp = client.post("/auth/demo")
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["role"] == "DEMO"
    token = body["access_token"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "demo@quickstock.ai"


def test_me_requires_valid_token(client: TestClient) -> None:
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401


def test_demo_cannot_access_admin_endpoint_but_admin_can(client: TestClient) -> None:
    demo_tok = client.post("/auth/demo").json()["access_token"]
    r_demo = client.get("/admin/status", headers={"Authorization": f"Bearer {demo_tok}"})
    assert r_demo.status_code == 403

    admin_tok = client.post(
        "/auth/login",
        json={"email": "admin@quickstock.ai", "password": "Admin@QuickStock2026"},
    ).json()["access_token"]
    r_admin = client.get("/admin/status", headers={"Authorization": f"Bearer {admin_tok}"})
    assert r_admin.status_code == 200
    assert r_admin.json()["role"] == "ADMIN"


def test_register_and_login_flow(client: TestClient) -> None:
    email = "pytest-owner@quickstock.ai"
    reg = client.post(
        "/auth/register",
        json={"email": email, "full_name": "Test Owner", "password": "strongpassword123"},
    )
    # Handle repeat test runs cleanly against local sqlite db
    assert reg.status_code in (201, 409)

    login = client.post("/auth/login", json={"email": email, "password": "strongpassword123"})
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "MANAGER"

    bad = client.post("/auth/login", json={"email": email, "password": "wrongpassword"})
    assert bad.status_code == 401
