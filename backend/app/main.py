"""QuickStock AI FastAPI application — Milestones 1 & 2."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from datetime import datetime, timezone
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import (
    OrderEvent,
    SessionLocal,
    User,
    UserRole,
    get_db,
    get_usage_counters,
    increment_usage_counter,
    init_db,
    seed_default_users,
)
from app.middleware import RequestLoggingAndRateLimitMiddleware, configure_structured_logging
from app.routers.auth import router as auth_router
from app.schemas import (
    AlertsResponse,
    ExplainResponse,
    ForecastResponse,
    HealthResponse,
    InventoryResponse,
)
from app.security import get_current_user, require_roles
from app.services.backtest import load_cached_backtest
from app.services.copilot_service import (
    build_morning_briefing,
    check_rate_limit,
    handle_copilot_chat,
)
from app.services.copilot_tools import execute_tool, export_tool_schemas
from app.services.messaging import WebChatProvider, get_channel_status
from app.services.csv_forecaster import forecast_from_csv_bytes
from app.services.model_store import ModelStore
from app.services.monte_carlo import run_monte_carlo
from app.services.order_simulator import get_recent_orders, simulate_orders
from app.services.restock_planner import generate_restock_plan
from app.services.what_if import run_what_if_scenario
from ml.catalog import CATEGORIES, ITEMS, STORES

model_store = ModelStore()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    configure_structured_logging(settings.log_level)
    init_db()
    with SessionLocal() as db:
        seed_default_users(db)
        # Seed initial order events on first start so the live feed is never empty
        existing_orders = db.scalar(select(func.count(OrderEvent.id))) or 0
        if existing_orders == 0:
            try:
                model_store.load()
                simulate_orders(db=db, model_store=model_store, store_id="STR01", count=6, seed=42)
            except FileNotFoundError:
                pass
    try:
        model_store.load()
    except FileNotFoundError:
        pass
    yield


app = FastAPI(
    title="QuickStock AI API",
    description=(
        "Explainable demand forecasting and smart inventory API for small retailers, "
        "kirana stores, and dark stores in India. Data is SYNTHETIC."
    ),
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestLoggingAndRateLimitMiddleware, max_requests_per_min=180)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    req_id = request.headers.get("X-Request-ID", "unknown")
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An unexpected server error occurred. Please try again shortly.",
            "request_id": req_id,
        },
    )

app.include_router(auth_router)


class WhatIfRequest(BaseModel):
    store_id: str = "STR01"
    item_id: str = "SKU001"
    demand_change_pct: float = Field(default=0.0, ge=-80.0, le=200.0)
    rain_mm: float = Field(default=0.0, ge=0.0, le=100.0)
    supplier_delay_hours: int = Field(default=0, ge=0, le=72)
    festival_toggle: bool = False
    is_promo: bool | None = None


class MonteCarloRequest(BaseModel):
    store_id: str = "STR01"
    item_id: str = "SKU001"
    n_sims: int = Field(default=1000, ge=100, le=10000)
    stock_level: int | None = Field(default=None, ge=0, le=100000)


class ToolExecuteRequest(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class CopilotChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=600)
    store_id: str = "STR01"
    language: str = Field(default="en", pattern="^(en|hi|te)$")


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    overall = model_store.metrics.get("overall", {})
    naive_wape = overall.get("naive_baseline", {}).get("wape_pct")
    xgb_wape = overall.get("xgboost_point", {}).get("wape_pct")
    return HealthResponse(
        status="ok" if model_store.models_loaded else "degraded",
        app=settings.app_name,
        env=settings.app_env,
        models_loaded=model_store.models_loaded,
        stores_count=len(STORES),
        items_count=len(ITEMS),
        snapshot_end=model_store.snapshot_end.isoformat() if model_store.snapshot_end else None,
        naive_wape_pct=naive_wape,
        xgboost_wape_pct=xgb_wape,
    )


@app.get("/keep-alive", tags=["system"])
def keep_alive() -> dict[str, Any]:
    """Lightweight endpoint for uptime pingers (e.g., UptimeRobot) to prevent cold starts."""
    return {
        "ok": True,
        "service": settings.app_name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/stats", tags=["system"])
def get_public_stats(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Privacy-friendly aggregate usage counters with zero personal data."""
    counters = get_usage_counters(db)
    return {
        "privacy": "Aggregate counts only — no IPs, emails, cookies, or personal data stored.",
        "counters": counters,
        "data_label": "REAL_APP_USAGE",
    }


@app.post("/stats/track", tags=["system"])
def track_usage_event(
    event: str = Query(..., pattern="^(visits|demo_logins|copilot_questions|csv_uploads)$"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    new_val = increment_usage_counter(db, event)
    return {"event": event, "count": new_val}


@app.get("/meta/catalog", tags=["system"])
def get_catalog() -> dict[str, Any]:
    return {
        "data_label": "SYNTHETIC",
        "categories": CATEGORIES,
        "stores": [s.to_dict() for s in STORES],
        "items": [i.to_dict() for i in ITEMS],
    }


@app.get("/meta/metrics", tags=["system"])
def get_metrics() -> dict[str, Any]:
    model_store.load()
    return {
        "data_label": "SYNTHETIC",
        "metrics": model_store.metrics,
    }


@app.get("/forecast", response_model=ForecastResponse, tags=["forecast"])
def get_forecast(
    store_id: str = Query(default="STR01", description="Store ID (STR01..STR10)"),
    item_id: str = Query(default="SKU001", description="Item ID (SKU001..SKU060)"),
    horizon_hours: int = Query(default=24, ge=1, le=72, description="Forecast horizon in hours"),
    rain_mm: float | None = Query(default=None, ge=0.0, le=100.0, description="Optional rainfall override (mm/hr)"),
    is_promo: bool | None = Query(default=None, description="Optional promotion flag override"),
) -> ForecastResponse:
    try:
        result = model_store.forecast(
            store_id=store_id,
            item_id=item_id,
            horizon_hours=horizon_hours,
            rain_mm=rain_mm,
            is_promo=is_promo,
        )
        return ForecastResponse(**result)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/explain", response_model=ExplainResponse, tags=["forecast"])
def get_explain(
    store_id: str = Query(default="STR01", description="Store ID (STR01..STR10)"),
    item_id: str = Query(default="SKU001", description="Item ID (SKU001..SKU060)"),
    hour_offset: int = Query(default=12, ge=1, le=48, description="Hours ahead to explain"),
    rain_mm: float | None = Query(default=None, ge=0.0, le=100.0),
    is_promo: bool | None = Query(default=None),
) -> ExplainResponse:
    try:
        result = model_store.explain(
            store_id=store_id,
            item_id=item_id,
            hour_offset=hour_offset,
            rain_mm=rain_mm,
            is_promo=is_promo,
        )
        return ExplainResponse(**result)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/inventory", response_model=InventoryResponse, tags=["inventory"])
def get_inventory(
    store_id: str = Query(default="STR01", description="Store ID (STR01..STR10)"),
) -> InventoryResponse:
    try:
        result = model_store.get_inventory(store_id=store_id)
        return InventoryResponse(**result)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/alerts", response_model=AlertsResponse, tags=["inventory"])
def get_alerts(
    store_id: str | None = Query(default=None, description="Optional store filter (STR01..STR10)"),
    limit: int = Query(default=30, ge=1, le=200),
) -> AlertsResponse:
    try:
        result = model_store.get_alerts(store_id=store_id, limit=limit)
        return AlertsResponse(**result)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# --- Milestone 2: Product Logic Endpoints ---

@app.post("/orders/simulate", tags=["orders"])
def post_simulate_orders(
    store_id: str | None = Query(default=None),
    count: int = Query(default=5, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    orders = simulate_orders(db=db, model_store=model_store, store_id=store_id, count=count)
    return {"created_count": len(orders), "orders": orders, "data_label": "SYNTHETIC"}


@app.get("/orders/recent", tags=["orders"])
def list_recent_orders(
    store_id: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_recent_orders(db=db, store_id=store_id, limit=limit)


@app.get("/restock-plan", tags=["product-logic"])
def get_restock_plan(
    store_id: str = Query(default="STR01"),
    budget_inr: float | None = Query(default=None, gt=0),
    max_items: int = Query(default=25, ge=1, le=60),
    only_needed: bool = Query(default=False),
) -> dict[str, Any]:
    try:
        return generate_restock_plan(
            model_store=model_store,
            store_id=store_id,
            budget_inr=budget_inr,
            max_items=max_items,
            only_needed=only_needed,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/what-if", tags=["product-logic"])
def post_what_if(payload: WhatIfRequest) -> dict[str, Any]:
    try:
        return run_what_if_scenario(
            model_store=model_store,
            store_id=payload.store_id,
            item_id=payload.item_id,
            demand_change_pct=payload.demand_change_pct,
            rain_mm=payload.rain_mm,
            supplier_delay_hours=payload.supplier_delay_hours,
            festival_toggle=payload.festival_toggle,
            is_promo=payload.is_promo,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/monte-carlo", tags=["product-logic"])
def post_monte_carlo(payload: MonteCarloRequest) -> dict[str, Any]:
    try:
        return run_monte_carlo(
            model_store=model_store,
            store_id=payload.store_id,
            item_id=payload.item_id,
            n_sims=payload.n_sims,
            stock_level=payload.stock_level,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/gut-vs-ai", tags=["product-logic"])
def get_gut_vs_ai() -> dict[str, Any]:
    return load_cached_backtest()


@app.post("/upload-forecast", tags=["product-logic"])
async def upload_and_forecast(
    file: UploadFile = File(...),
    horizon_days: int = Query(default=7, ge=1, le=30),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file.")
    raw = await file.read()
    try:
        res = forecast_from_csv_bytes(raw_bytes=raw, filename=file.filename, horizon_days=horizon_days)
        increment_usage_counter(db, "csv_uploads")
        return res
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/tools/schema", tags=["copilot-tools"])
def list_tool_schemas() -> dict[str, Any]:
    schemas = export_tool_schemas(model_store)
    return {"count": len(schemas), "tools": schemas}


@app.post("/tools/execute", tags=["copilot-tools"])
def run_tool_endpoint(
    payload: ToolExecuteRequest,
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Authenticated endpoint for executing registered Copilot tools directly."""
    try:
        output = execute_tool(model_store, payload.name, payload.arguments)
        return {"tool": payload.name, "output": output}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TypeError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid tool arguments: {exc}") from exc


@app.get("/admin/status", tags=["auth"])
def admin_only_status(user: User = Depends(require_roles(UserRole.ADMIN))) -> dict[str, Any]:
    return {
        "ok": True,
        "admin_email": user.email,
        "models_loaded": model_store.models_loaded,
        "role": user.role,
    }


# --- Milestone 4: Kirana Copilot Endpoints ---

@app.post("/copilot/chat", tags=["copilot"])
def copilot_chat(
    payload: CopilotChatRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    client_ip = request.client.host if request.client else "anon"
    allowed, _ = check_rate_limit(client_ip)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded ({settings.copilot_rate_limit_per_min} questions/min). Please wait a moment.",
        )
    try:
        raw_reply = handle_copilot_chat(
            model_store=model_store,
            message=payload.message,
            store_id=payload.store_id,
            language=payload.language,
            client_key=client_ip,
        )
        increment_usage_counter(db, "copilot_questions")
        return WebChatProvider().format_reply(raw_reply)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/copilot/briefing", tags=["copilot"])
def copilot_morning_briefing(store_id: str = Query(default="STR01")) -> dict[str, Any]:
    try:
        return build_morning_briefing(model_store=model_store, store_id=store_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/copilot/channels", tags=["copilot"])
def copilot_channels() -> dict[str, Any]:
    return {
        "primary_channel": "webchat",
        "channels": get_channel_status(),
        "note": "WhatsApp and Telegram are optional adapters kept OFF by default via env flags.",
    }
