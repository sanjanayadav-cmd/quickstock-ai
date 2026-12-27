# QuickStock AI — System Architecture

## High-Level Overview

QuickStock AI separates concerns cleanly into four layers:

1. **Presentation Layer (`frontend/`):** Next.js 15.5 (App Router, TypeScript, Tailwind CSS) serving static prerendered shells with dynamic client hydration for charts (`Recharts`), maps (`react-leaflet`), `Ctrl+K` navigation (`cmdk`), voice I/O (Web Speech API), and the floating **Kirana Copilot**.
2. **API & Security Layer (`backend/app/`):** FastAPI with structured JSON request logging, `X-Request-ID` tracing, global exception handling (no leaked tracebacks), security headers, CORS locked to `ALLOWED_ORIGINS`, per-IP rate limiting, and `PyJWT` + `bcrypt` RBAC (`ADMIN`, `MANAGER`, `DEMO`).
3. **ML & Product Logic Layer (`backend/ml/`, `backend/app/services/`):**
   - `ModelStore`: loads 4 compact XGBoost native JSON models (`4.17 MB` total) and a 14-day Parquet snapshot (`0.21 MB`) once at startup into memory.
   - `ShapExplainerService`: lazy `shap.TreeExplainer` turning numerical contributions into plain English.
   - Product engines: `restock_planner.py`, `what_if.py`, `monte_carlo.py`, `backtest.py`, `csv_forecaster.py`, `order_simulator.py`.
   - `copilot_tools.py`: single typed Python registry + OpenAI/Groq/Gemini JSON Schemas.
4. **Persistence & External Integrations:** SQLAlchemy 2.0 ORM (`users`, `order_events`, `usage_counters`) targeting SQLite locally and Neon PostgreSQL in production, Open-Meteo for free weather forecasts, and Groq/Gemini free-tier LLMs behind `LLMProvider`.

## Copilot Tool-Execution Flow

```mermaid
sequenceDiagram
    participant U as User (Text or Voice)
    participant UI as Kirana Copilot UI
    participant API as FastAPI /copilot/chat
    participant G as Guardrails
    participant LLM as LLMProvider (Groq/Gemini/Det.)
    participant T as Backend Tool Registry
    participant ML as XGBoost / SHAP / Monte Carlo

    U->>UI: "Why will milk run out tomorrow?"
    UI->>API: POST /copilot/chat (store_id, language)
    API->>G: Rate limit + 600-char cap + Injection check
    G-->>API: Clean message
    API->>LLM: plan_tool_calls(message, TOOL_SCHEMAS)
    LLM-->>API: [{name: "explain_forecast", args: {STR01, SKU001}}]
    API->>T: execute_tool("explain_forecast", args)
    T->>ML: Run XGBoost + TreeExplainer
    ML-->>T: Real numbers + plain-English reasons
    T-->>API: Tool output JSON
    API->>LLM: synthesize_answer(outputs, language)
    LLM-->>API: Grounded text (no invented numbers)
    API-->>UI: {reply, cards, actions, based_on}
    UI-->>U: Renders SHAP card + reads aloud (optional)
```

## Database Schema (SQLAlchemy 2.0)

| Table | Purpose | Personal Data? |
| --- | --- | --- |
| `users` | Auth accounts (`email`, `full_name`, `hashed_password`, `role`, `default_store_id`) | Only for user accounts |
| `order_events` | Simulated live store order feed (`store_id`, `item_id`, `quantity`, `revenue_inr`, `channel`, `created_at`) | None (synthetic) |
| `usage_counters` | Public `/stats` aggregate counts (`metric_name`, `count`, `updated_at`) | **Zero PII** |

## API Surface Summary

- **System:** `GET /health`, `GET /keep-alive`, `GET /stats`, `POST /stats/track`, `GET /meta/catalog`, `GET /meta/metrics`
- **Auth:** `POST /auth/demo`, `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `GET /admin/status`
- **Forecast & Explain:** `GET /forecast`, `GET /explain`, `GET /inventory`, `GET /alerts`
- **Product Logic:** `GET /restock-plan`, `POST /what-if`, `POST /monte-carlo`, `GET /gut-vs-ai`, `POST /upload-forecast`, `POST /orders/simulate`, `GET /orders/recent`
- **Copilot & Tools:** `GET /tools/schema`, `POST /tools/execute`, `POST /copilot/chat`, `GET /copilot/briefing`, `GET /copilot/channels`

## Security & Free-Tier Reliability Controls

- Direct `bcrypt` hashing (no `passlib`), HS256 JWTs with expiration, self-registration locked to `MANAGER` role.
- Never commits `.env`, secrets, `node_modules`, raw 33 MB parquet, or binaries over 50 MB.
- `.gitignore` explicitly unignores `frontend/src/lib/` to override Python's `lib/` rule.
- Security headers (`nosniff`, `DENY`), locked CORS origins, global rate limiter (`180/min`) + stricter Copilot limiter (`15/min`) + `LLM_DAILY_CALL_CAP` (`200/day`).
- Free-tier cold starts handled by `/keep-alive` (UptimeRobot) + friendly UI wake-up banner.
