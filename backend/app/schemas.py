"""Pydantic schemas for QuickStock AI Milestone 1 API endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app: str
    env: str
    models_loaded: bool
    stores_count: int
    items_count: int
    data_label: str = "SYNTHETIC"
    snapshot_end: str | None = None
    naive_wape_pct: float | None = None
    xgboost_wape_pct: float | None = None


class HourlyForecastPoint(BaseModel):
    timestamp: str
    hour: int
    predicted: float = Field(ge=0)
    p10: float = Field(ge=0)
    p50: float = Field(ge=0)
    p90: float = Field(ge=0)
    is_festival: bool
    festival_name: str | None = None
    rain_mm: float
    temperature_c: float
    is_promo: bool


class ForecastResponse(BaseModel):
    store_id: str
    store_name: str
    city: str
    item_id: str
    item_name: str
    category: str
    unit: str
    horizon_hours: int
    total_predicted: float
    total_p10: float
    total_p50: float
    total_p90: float
    recommended_stock: int
    data_label: str = "SYNTHETIC"
    model_version: str = "xgboost-quantile-v1"
    points: list[HourlyForecastPoint]


class FeatureContribution(BaseModel):
    feature: str
    label: str
    value: float
    shap_value: float
    direction: Literal["up", "down", "neutral"]
    plain_text: str


class ExplainResponse(BaseModel):
    store_id: str
    store_name: str
    item_id: str
    item_name: str
    category: str
    timestamp: str
    baseline_value: float
    predicted_value: float
    p10: float
    p50: float
    p90: float
    summary: str
    reasons: list[str]
    contributions: list[FeatureContribution]
    data_label: str = "SYNTHETIC"


class InventoryItemResponse(BaseModel):
    store_id: str
    store_name: str
    city: str
    item_id: str
    item_name: str
    category: str
    unit: str
    price_inr: float
    cost_inr: float
    perishability_days: int
    on_hand: int
    reorder_point: int
    par_level: int
    avg_daily_units: float
    forecast_next_24h: float
    forecast_p10_24h: float
    forecast_p90_24h: float
    days_of_cover: float
    status: Literal["critical", "low", "healthy", "overstock"]
    suggested_order_qty: int


class InventoryResponse(BaseModel):
    store_id: str
    total_skus: int
    critical_count: int
    low_count: int
    healthy_count: int
    overstock_count: int
    items: list[InventoryItemResponse]
    data_label: str = "SYNTHETIC"


class AlertItem(BaseModel):
    alert_id: str
    store_id: str
    store_name: str
    item_id: str
    item_name: str
    category: str
    alert_type: Literal["stockout_risk", "overstock", "festival_surge"]
    severity: Literal["high", "medium", "low"]
    on_hand: int
    forecast_next_24h: float
    hours_until_stockout: float | None = None
    message: str
    recommended_action: str


class AlertsResponse(BaseModel):
    store_id: str | None
    total_alerts: int
    high_severity: int
    alerts: list[AlertItem]
    data_label: str = "SYNTHETIC"
