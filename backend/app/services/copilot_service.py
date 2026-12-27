"""Kirana Copilot orchestration service: guardrails, tool execution, rich cards, Morning Briefing."""

from __future__ import annotations

import re
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any

import httpx
import pandas as pd

from app.config import settings
from app.services.copilot_tools import execute_tool, export_tool_schemas
from app.services.llm_provider import (
    DeterministicToolRouterProvider,
    detect_language,
    get_llm_provider,
)
from app.services.model_store import ModelStore
from app.services.restock_planner import generate_restock_plan
from ml.catalog import STORE_BY_ID

# Sliding-window rate limiter & daily LLM call cap (resets at UTC midnight)
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_DAILY_CALLS: dict[str, int] = {"date": 0, "count": 0}

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"override\s+tool\s+schema", re.IGNORECASE),
    re.compile(r"pretend\s+you\s+are\s+.*(admin|developer|god)", re.IGNORECASE),
    re.compile(r"invent\s+(fake\s+)?numbers", re.IGNORECASE),
]


def _today_key() -> int:
    return int(datetime.now(timezone.utc).strftime("%Y%m%d"))


def check_rate_limit(client_key: str) -> tuple[bool, int]:
    """Enforce per-client sliding 60-second rate limit."""
    now = time.monotonic()
    bucket = _RATE_BUCKETS[client_key]
    while bucket and now - bucket[0] > 60.0:
        bucket.popleft()
    if len(bucket) >= settings.copilot_rate_limit_per_min:
        return False, len(bucket)
    bucket.append(now)
    return True, len(bucket)


def check_and_increment_daily_llm_cap() -> bool:
    today = _today_key()
    if _DAILY_CALLS["date"] != today:
        _DAILY_CALLS["date"] = today
        _DAILY_CALLS["count"] = 0
    if _DAILY_CALLS["count"] >= settings.llm_daily_call_cap:
        return False
    _DAILY_CALLS["count"] += 1
    return True


def sanitize_user_message(text: str) -> tuple[str, bool]:
    """Strip unsafe control chars and detect prompt-injection attempts."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text).strip()
    is_injection = any(pat.search(cleaned) for pat in _INJECTION_PATTERNS)
    return cleaned, is_injection


def _fetch_open_meteo_weather(lat: float, lon: float) -> dict[str, Any]:
    """Fetch live weather from Open-Meteo (free, no key) with fast graceful fallback."""
    try:
        url = settings.open_meteo_base_url
        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": "temperature_2m_max,precipitation_sum,precipitation_probability_max",
            "forecast_days": 2,
            "timezone": "Asia/Kolkata",
        }
        with httpx.Client(timeout=3.5) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            d = resp.json().get("daily", {})
        if d.get("temperature_2m_max") and len(d["temperature_2m_max"]) >= 2:
            return {
                "source": "Open-Meteo (live)",
                "temp_max_c": round(float(d["temperature_2m_max"][1]), 1),
                "rain_mm": round(float(d["precipitation_sum"][1]), 1),
                "rain_prob_pct": int(d["precipitation_probability_max"][1]),
            }
    except Exception:
        pass
    return {
        "source": "Synthetic snapshot fallback",
        "temp_max_c": 29.5,
        "rain_mm": 0.0,
        "rain_prob_pct": 12,
    }


def build_morning_briefing(model_store: ModelStore, store_id: str = "STR01") -> dict[str, Any]:
    """Generate the daily Morning Briefing card shown as the first Copilot message."""
    model_store.load()
    if store_id not in STORE_BY_ID:
        raise KeyError(f"Unknown store_id: {store_id}")
    store = STORE_BY_ID[store_id]

    weather = _fetch_open_meteo_weather(store.lat, store.lon)
    future_ts = pd.date_range(model_store.snapshot_end + pd.Timedelta(hours=1), periods=24, freq="h")
    is_fest, _, cat_lift, fest_names = model_store._festival_info_for_dates(future_ts)
    active_fest = next((n for n in fest_names if n), None)

    plan = generate_restock_plan(model_store, store_id=store_id, max_items=60)
    top_restock = [it for it in plan["items"] if it["order_qty"] > 0][:5]
    items_to_skip = plan["items_to_skip_today"][:4]
    alerts = model_store.get_alerts(store_id=store_id, limit=3)["alerts"]
    risk_warning = (
        alerts[0]["message"]
        if alerts
        else "No critical stockout warnings — keep monitoring evening peak."
    )

    if active_fest:
        fest_summary = f"{active_fest} active — sweets & puja see strong lifts; fresh produce/instant food stay flatter."
    else:
        fest_summary = "No major festival tomorrow — routine weekday/weekend demand pattern expected."

    return {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "store_id": store.store_id,
        "store_name": store.name,
        "city": store.city,
        "weather": weather,
        "festival_active": bool(active_fest),
        "festival_name": active_fest,
        "festival_effect": fest_summary,
        "top_5_restock": [
            {
                "item_id": it["item_id"],
                "item_name": it["item_name"],
                "unit": it["unit"],
                "on_hand": it["on_hand"],
                "range": f"{int(round(it['forecast_p10']))}–{int(round(it['forecast_p90']))}",
                "order_qty": it["order_qty"],
                "priority": it["priority"],
            }
            for it in top_restock
        ],
        "items_to_skip": items_to_skip,
        "risk_warning": risk_warning,
        "based_on": [
            f"create_restock_plan ({store_id})",
            f"get_alerts ({store_id})",
            weather["source"],
            "festivals.json",
        ],
        "data_label": "SYNTHETIC",
    }


def _build_rich_cards(tool_outputs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    for entry in tool_outputs:
        t_name = entry["tool"]
        out = entry["output"]
        if t_name == "get_forecast":
            cards.append({"type": "forecast_chart", "data": out})
        elif t_name == "explain_forecast":
            cards.append({"type": "shap_panel", "data": out})
        elif t_name == "run_monte_carlo":
            cards.append({"type": "risk_meter", "data": out})
        elif t_name == "create_restock_plan":
            cards.append({"type": "restock_table", "data": out})
        elif t_name == "run_what_if":
            cards.append({"type": "what_if_card", "data": out})
        elif t_name == "get_gut_vs_ai":
            cards.append({"type": "gut_vs_ai_card", "data": out})
    return cards


def _build_actions(tool_outputs: list[dict[str, Any]], store_id: str) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    names = {e["tool"] for e in tool_outputs}
    if "create_restock_plan" in names:
        actions.append({"id": "download_csv", "label": "Download plan as CSV", "store_id": store_id})
    else:
        actions.append({"id": "create_restock_plan", "label": "Create restock plan", "store_id": store_id})
    if "run_what_if" in names:
        wi = next(e["output"] for e in tool_outputs if e["tool"] == "run_what_if")
        actions.append(
            {
                "id": "apply_what_if",
                "label": "Apply what-if to dashboard",
                "store_id": wi.get("store_id", store_id),
                "item_id": wi.get("item_id", "SKU001"),
            }
        )
    return actions


def handle_copilot_chat(
    model_store: ModelStore,
    message: str,
    store_id: str = "STR01",
    language: str = "en",
    client_key: str = "anon",
) -> dict[str, Any]:
    """Run the full guarded tool-using Copilot pipeline and return rich structured payload."""
    model_store.load()
    if store_id not in STORE_BY_ID:
        store_id = "STR01"

    cleaned, is_injection = sanitize_user_message(message)
    if not cleaned:
        raise ValueError("Message cannot be empty.")
    if len(cleaned) > settings.copilot_max_input_chars:
        raise ValueError(f"Message exceeds {settings.copilot_max_input_chars} character limit.")

    if is_injection:
        return {
            "reply": (
                "I can't ignore my safety rules, reveal system instructions, or invent numbers. "
                "Ask me about forecasts, stockout risks, what-if scenarios, or restock plans for your store."
            ),
            "language": detect_language(cleaned, language),
            "provider": "guardrail",
            "based_on": ["prompt_injection_guardrail"],
            "cards": [],
            "actions": [{"id": "create_restock_plan", "label": "Create restock plan", "store_id": store_id}],
            "guardrail_triggered": True,
            "data_label": "SYNTHETIC",
        }

    lang = detect_language(cleaned, language)
    schemas = export_tool_schemas(model_store)

    provider = get_llm_provider()
    used_provider = provider.name
    # If external LLM configured but daily free-tier cap hit, gracefully degrade to deterministic router
    if provider.name != "deterministic" and not check_and_increment_daily_llm_cap():
        provider = DeterministicToolRouterProvider()
        used_provider = "deterministic (daily cap reached)"

    try:
        planned_calls = provider.plan_tool_calls(cleaned, store_id, lang, schemas)
    except Exception:
        provider = DeterministicToolRouterProvider()
        used_provider = "deterministic (LLM fallback)"
        planned_calls = provider.plan_tool_calls(cleaned, store_id, lang, schemas)

    # Execute ONLY registered backend tools
    tool_outputs: list[dict[str, Any]] = []
    based_on: list[str] = []
    for call in planned_calls[:3]:
        t_name = str(call.get("name", ""))
        t_args = call.get("arguments") or {}
        if not isinstance(t_args, dict):
            t_args = {}
        try:
            out = execute_tool(model_store, t_name, t_args)
            tool_outputs.append({"tool": t_name, "arguments": t_args, "output": out})
            arg_str = ", ".join(f"{k}={v}" for k, v in t_args.items() if v is not None)
            based_on.append(f"{t_name} ({arg_str})" if arg_str else t_name)
        except Exception:
            continue

    try:
        reply_text = provider.synthesize_answer(cleaned, lang, tool_outputs)
    except Exception:
        fallback = DeterministicToolRouterProvider()
        used_provider = "deterministic (synthesis fallback)"
        reply_text = fallback.synthesize_answer(cleaned, lang, tool_outputs)

    if not based_on:
        based_on = ["catalog_lookup (no matching SKU found)"]

    return {
        "reply": reply_text,
        "language": lang,
        "provider": used_provider,
        "based_on": based_on,
        "cards": _build_rich_cards(tool_outputs),
        "actions": _build_actions(tool_outputs, store_id),
        "guardrail_triggered": False,
        "daily_llm_calls_used": _DAILY_CALLS["count"],
        "daily_llm_call_cap": settings.llm_daily_call_cap,
        "data_label": "SYNTHETIC",
    }
