"""QuickStock AI FastAPI application — Milestone 1 Core API."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.schemas import (
    AlertsResponse,
    ExplainResponse,
    ForecastResponse,
    HealthResponse,
    InventoryResponse,
)
from app.services.model_store import ModelStore
from ml.catalog import CATEGORIES, ITEMS, STORES

model_store = ModelStore()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    try:
        model_store.load()
    except FileNotFoundError:
        # Allow /health to report degraded clearly until `python -m ml.train` runs
        pass
    yield


app = FastAPI(
    title="QuickStock AI API",
    description=(
        "Explainable demand forecasting and smart inventory API for small retailers, "
        "kirana stores, and dark stores in India. Data is SYNTHETIC."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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


@app.get("/meta/catalog", tags=["system"])
def get_catalog() -> dict:
    return {
        "data_label": "SYNTHETIC",
        "categories": CATEGORIES,
        "stores": [s.to_dict() for s in STORES],
        "items": [i.to_dict() for i in ITEMS],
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
