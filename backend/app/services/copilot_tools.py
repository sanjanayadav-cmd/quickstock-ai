"""Typed Python tool registry with JSON schemas for the Kirana Copilot (Milestone 4).

Every QuickStock AI capability is exposed here as:
1. A clean, typed Python callable taking explicit arguments and returning structured dicts.
2. An OpenAI/Groq/Gemini-compatible JSON Schema tool definition (`TOOL_SCHEMAS`).

The LLM Copilot will answer strictly from these tool outputs and never invent numbers.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from app.services.backtest import load_cached_backtest
from app.services.model_store import ModelStore
from app.services.monte_carlo import run_monte_carlo
from app.services.restock_planner import generate_restock_plan
from app.services.what_if import run_what_if_scenario


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    parameters_schema: dict[str, Any]
    fn: Callable[..., dict[str, Any]]

    def to_openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters_schema,
            },
        }


def build_tool_registry(model_store: ModelStore) -> dict[str, ToolDefinition]:
    """Instantiate the full Copilot tool registry bound to the active ModelStore."""

    def tool_get_forecast(
        store_id: str = "STR01",
        item_id: str = "SKU001",
        horizon_hours: int = 24,
        rain_mm: float | None = None,
        is_promo: bool | None = None,
    ) -> dict[str, Any]:
        """Get hourly point and P10/P50/P90 quantile forecast range for a store + item."""
        return model_store.forecast(
            store_id=store_id,
            item_id=item_id,
            horizon_hours=max(1, min(int(horizon_hours), 72)),
            rain_mm=rain_mm,
            is_promo=is_promo,
        )

    def tool_explain_forecast(
        store_id: str = "STR01",
        item_id: str = "SKU001",
        hour_offset: int = 12,
        rain_mm: float | None = None,
        is_promo: bool | None = None,
    ) -> dict[str, Any]:
        """Explain WHY the forecast has that value using SHAP values turned into plain English."""
        return model_store.explain(
            store_id=store_id,
            item_id=item_id,
            hour_offset=max(1, min(int(hour_offset), 48)),
            rain_mm=rain_mm,
            is_promo=is_promo,
        )

    def tool_get_inventory(store_id: str = "STR01") -> dict[str, Any]:
        """Look up live on-hand stock, days of cover, status, and 24h forecast for all 60 SKUs in a store."""
        return model_store.get_inventory(store_id=store_id)

    def tool_get_alerts(store_id: str | None = None, limit: int = 15) -> dict[str, Any]:
        """Retrieve prioritized stockout countdown, perishable overstock, and festival surge alerts."""
        return model_store.get_alerts(store_id=store_id, limit=max(1, min(int(limit), 50)))

    def tool_create_restock_plan(
        store_id: str = "STR01",
        budget_inr: float | None = None,
        max_items: int = 15,
        only_needed: bool = False,
    ) -> dict[str, Any]:
        """Create a cost-aware Newsvendor restock plan ranked by INR financial risk."""
        return generate_restock_plan(
            model_store=model_store,
            store_id=store_id,
            budget_inr=budget_inr,
            max_items=max(1, min(int(max_items), 60)),
            only_needed=only_needed,
        )

    def tool_run_what_if(
        store_id: str = "STR01",
        item_id: str = "SKU001",
        demand_change_pct: float = 0.0,
        rain_mm: float = 0.0,
        supplier_delay_hours: int = 0,
        festival_toggle: bool = False,
    ) -> dict[str, Any]:
        """Run a what-if simulation comparing baseline vs demand shock, rain, supplier delay, or festival."""
        return run_what_if_scenario(
            model_store=model_store,
            store_id=store_id,
            item_id=item_id,
            demand_change_pct=float(demand_change_pct),
            rain_mm=float(rain_mm),
            supplier_delay_hours=int(supplier_delay_hours),
            festival_toggle=bool(festival_toggle),
        )

    def tool_run_monte_carlo(
        store_id: str = "STR01",
        item_id: str = "SKU001",
        n_sims: int = 1000,
        stock_level: int | None = None,
    ) -> dict[str, Any]:
        """Simulate tomorrow's demand 1,000 times to compute stockout probability, expected waste, and optimal stock."""
        return run_monte_carlo(
            model_store=model_store,
            store_id=store_id,
            item_id=item_id,
            n_sims=max(100, min(int(n_sims), 5000)),
            stock_level=stock_level,
        )

    def tool_get_gut_vs_ai() -> dict[str, Any]:
        """Return the real 60-day held-out backtest comparing typical owner (+30% festival rule) vs QuickStock AI."""
        return load_cached_backtest()

    tools = [
        ToolDefinition(
            name="get_forecast",
            description="Get hourly demand forecast with P10/P50/P90 quantile ranges and recommended stock for a store and item.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string", "description": "Store ID (STR01..STR10). Default STR01."},
                    "item_id": {"type": "string", "description": "Item ID (SKU001..SKU060). Default SKU001."},
                    "horizon_hours": {"type": "integer", "minimum": 1, "maximum": 72, "default": 24},
                    "rain_mm": {"type": ["number", "null"], "description": "Optional rainfall override in mm/hr."},
                    "is_promo": {"type": ["boolean", "null"], "description": "Optional promotion override."},
                },
                "required": ["store_id", "item_id"],
            },
            fn=tool_get_forecast,
        ),
        ToolDefinition(
            name="explain_forecast",
            description="Explain WHY a forecast is high or low using real SHAP feature contributions turned into plain English.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string", "description": "Store ID (STR01..STR10)."},
                    "item_id": {"type": "string", "description": "Item ID (SKU001..SKU060)."},
                    "hour_offset": {"type": "integer", "minimum": 1, "maximum": 48, "default": 12},
                    "rain_mm": {"type": ["number", "null"]},
                    "is_promo": {"type": ["boolean", "null"]},
                },
                "required": ["store_id", "item_id"],
            },
            fn=tool_explain_forecast,
        ),
        ToolDefinition(
            name="get_inventory",
            description="Look up current inventory stock, days of cover, status, and 24h forecast across SKUs in a store.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string", "description": "Store ID (STR01..STR10)."},
                },
                "required": ["store_id"],
            },
            fn=tool_get_inventory,
        ),
        ToolDefinition(
            name="get_alerts",
            description="Get stockout countdown alerts, perishable overstock warnings, and festival surge alerts.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "store_id": {"type": ["string", "null"], "description": "Optional store ID filter."},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 15},
                },
                "required": [],
            },
            fn=tool_get_alerts,
        ),
        ToolDefinition(
            name="create_restock_plan",
            description="Generate a cost-aware restock plan ranked by INR financial risk using perishability, margin, and stockout cost.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string", "description": "Store ID (STR01..STR10)."},
                    "budget_inr": {"type": ["number", "null"], "description": "Optional maximum order budget in INR."},
                    "max_items": {"type": "integer", "minimum": 1, "maximum": 60, "default": 15},
                    "only_needed": {"type": "boolean", "default": False},
                },
                "required": ["store_id"],
            },
            fn=tool_create_restock_plan,
        ),
        ToolDefinition(
            name="run_what_if",
            description="Simulate demand shifts, rainfall, supplier delays, or a festival toggle on a store item.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string"},
                    "item_id": {"type": "string"},
                    "demand_change_pct": {"type": "number", "minimum": -80, "maximum": 200, "default": 0},
                    "rain_mm": {"type": "number", "minimum": 0, "maximum": 100, "default": 0},
                    "supplier_delay_hours": {"type": "integer", "minimum": 0, "maximum": 72, "default": 0},
                    "festival_toggle": {"type": "boolean", "default": False},
                },
                "required": ["store_id", "item_id"],
            },
            fn=tool_run_what_if,
        ),
        ToolDefinition(
            name="run_monte_carlo",
            description="Run a 1,000-trial Monte Carlo simulation of tomorrow's demand to measure stockout probability and optimal stock.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string"},
                    "item_id": {"type": "string"},
                    "n_sims": {"type": "integer", "minimum": 100, "maximum": 5000, "default": 1000},
                    "stock_level": {"type": ["integer", "null"], "description": "Optional stock level to evaluate."},
                },
                "required": ["store_id", "item_id"],
            },
            fn=tool_run_monte_carlo,
        ),
        ToolDefinition(
            name="get_gut_vs_ai",
            description="Get real 60-day held-out backtest results comparing Gut (+30% festival rule) vs QuickStock AI (waste %, stockout %, INR saved).",
            parameters_schema={"type": "object", "properties": {}, "required": []},
            fn=tool_get_gut_vs_ai,
        ),
    ]
    return {t.name: t for t in tools}


def export_tool_schemas(model_store: ModelStore) -> list[dict[str, Any]]:
    registry = build_tool_registry(model_store)
    return [t.to_openai_schema() for t in registry.values()]


def execute_tool(model_store: ModelStore, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    registry = build_tool_registry(model_store)
    if name not in registry:
        raise KeyError(f"Unknown tool: {name}")
    tool = registry[name]
    args = arguments or {}
    return tool.fn(**args)
