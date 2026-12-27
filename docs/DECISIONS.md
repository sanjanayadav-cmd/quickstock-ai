# Architecture & Design Decisions

All autonomous defaults chosen while building **QuickStock AI** are recorded here with their rationale.

## ADR-001: Synthetic Data Scope & Determinism
- **Decision:** Generate **10 stores × 60 SKUs × hourly sales for 18 months** (`2025-06-25` to `2026-12-24`, `548` days, `13,152` hours/SKU/store = `7,891,200` total hourly rows) with a fixed NumPy seed (`42`). Store metadata spans real Indian city clusters (Bengaluru, Hyderabad, Mumbai, Delhi NCR, Chennai, Pune) with store formats (`kirana` and `dark_store`).
- **Rationale:** Covers two full Diwali cycles plus Holi, Eid, Raksha Bandhan, Ganesh Chaturthi, Navratri, Dussehra, Onam, Pongal, Independence Day, Republic Day, and Christmas. Every number is reproducible and honestly labeled as **SYNTHETIC**.
- **Storage tradeoff:** Full raw hourly parquet (`backend/data/raw/sales_hourly.parquet`) is gitignored so the repo stays lightweight. A compact serving snapshot (`backend/artifacts/serving_snapshot.parquet`, last 14 days) is kept under 50MB for fast cold starts and low RAM usage on free-tier hosting.

## ADR-002: Operating-Hour Masking vs. Full 24h Series
- **Decision:** Generate full 24-hour timestamps for all stores (dark stores run 00:00–23:59; neighborhood kirana stores have near-zero overnight demand 00:00–05:59). Feature engineering preserves the full hourly grid for exact `lag_24` and `lag_168` alignment.
- **Rationale:** Reflects real Indian retail behavior while keeping lag shifts mathematically clean without missing-row drift.

## ADR-003: Time-Based Train/Test Split (No Leakage)
- **Decision:** Never use random splits. Hold out the **final 60 days** (`2026-10-26` to `2026-12-24`) as the strictly unseen test set. This test window intentionally includes **Diwali (Nov 8, 2026)**, Bhai Dooj, and late-December holiday demand so models are evaluated on real unseen festival shifts.
- **Metrics:** Report both **WAPE** (primary — robust to zero/low-volume hours) and **MAPE** (computed on `actual >= 1` to avoid division by zero, explicitly documented alongside the exact threshold). Also evaluate RMSE and MAE.

## ADR-004: Model Family & Quantile Ranges
- **Decision:** Compare a **Seasonal Naive baseline** (`same hour last week`, `lag_168`) against **XGBoost (`tree_method="hist"`)** for:
  - Point forecast (`reg:squarederror`)
  - Quantile forecasts (`reg:quantileerror`, `quantile_alpha` = `0.10`, `0.50`, `0.90`) for P10–P90 prediction intervals.
- **Post-processing:** Clip predictions at `0.0` and enforce monotonicity (`p10 <= p50 <= p90`) so quantile crossing never confuses shopkeepers.
- **Memory & Repo Size:** Compact `float32` feature matrices and `max_bin=128` keep each serialized model well below 50MB and fast to load on free hosting (512MB RAM).

## ADR-005: Explainability (SHAP → Plain English)
- **Decision:** Use `shap.TreeExplainer` on the XGBoost model and map top positive/negative feature contributions into jargon-free shopkeeper English (e.g., *"Diwali lift (+2.4 units) because sweets spike during festive week"*), plus structured JSON so the frontend waterfall chart (Milestone 3) and Kirana Copilot (Milestone 4) share one source of truth.

## ADR-006: Python Runtime Compatibility
- **Decision:** Local development runs on Python 3.13 (available on the workstation); Docker/Render targets Python 3.11 as requested. Dependencies in `backend/requirements.txt` use version floors compatible with Python 3.11–3.13.

## ADR-007: Git & Artifact Hygiene
- **Decision:** Never commit `.env`, secrets, `node_modules`, raw multi-million-row datasets, or any file over 50MB. Trained model binaries under `backend/artifacts/` are checked for size before committing so they stay small and deployable.

## ADR-008: Channel-Agnostic Copilot (Milestone 4)
- **Decision:** Design a `MessagingProvider` interface (`backend/app/services/messaging.py`) with `WebChatProvider` (in-app floating drawer + full-screen `/copilot` + voice orb) as the primary implementation. Optional `WhatsAppProvider` (Twilio sandbox) and `TelegramProvider` remain **OFF by default** behind env flags (`ENABLE_WHATSAPP_CHANNEL=false`, `ENABLE_TELEGRAM_CHANNEL=false`) because external messaging platforms can be blocked or restricted. The product works 100% with WebChat alone.

## ADR-013: Zero-Hallucination LLM Provider & Deterministic Fallback
- **Decision:** Put Groq (`llama-3.3-70b-versatile`) and Gemini (`gemini-2.0-flash`) free-tier function calling behind a clean `LLMProvider` interface (`backend/app/services/llm_provider.py`). When no API key is configured, an external API is down, or `LLM_DAILY_CALL_CAP` is reached, `DeterministicToolRouterProvider` seamlessly routes EN/HI/TE questions to the exact same 8 backend tools and renders grounded answers strictly from tool outputs.
- **Guardrails:** 600-character input limit, per-IP sliding-window rate limit (15 req/min), regex + system-prompt injection defense, daily LLM call cap, and mandatory `based_on` tool attribution on every reply.

## ADR-009: Auth & Password Hashing (Milestone 2)
- **Decision:** Use `PyJWT` (HS256) with role-based claims (`ADMIN`, `MANAGER`, `DEMO`) and direct `bcrypt` hashing (avoiding `passlib` due to Python 3.13 / bcrypt 4+ incompatibilities). Provide one-click `POST /auth/demo` issuing a `DEMO` (read-friendly Demo Manager) token pre-loaded with synthetic data so recruiters never hit a signup wall.
- **Database:** SQLAlchemy 2.0 ORM supporting SQLite locally (`sqlite:///./quickstock.db`) and Neon PostgreSQL in production (`DATABASE_URL`).

## ADR-010: Cost-Aware Restock Ranking (Newsvendor Critical Ratio)
- **Decision:** Instead of blindly stocking the point forecast, compute each SKU's **critical ratio** `CR = Cu / (Cu + Co)`, where `Cu` is the stockout cost (lost margin + churn penalty) and `Co` is the overstock cost (unit cost × perishability spoilage risk + holding cost). Map `CR` directly onto the P10–P90 quantile forecast range — so highly perishable items (milk, 2-day shelf life) lean toward the conservative lower end, while high-margin shelf-stable items (chips, 120-day shelf life) lean toward the upper end. Rank the restock plan by expected financial risk (`INR at risk`).

## ADR-011: Gut vs AI Backtest & Monte Carlo Simulation
- **Decision:** Precompute the "Gut vs AI" backtest on the **real 60-day unseen test set** (`2026-10-26` → `2026-12-24`, `35,400` evaluated store-item-days after 1-day shift for trailing baseline, including Diwali 2026) comparing a typical owner rule (`trailing 7-day average`, flat `+30%` on festival days) against our XGBoost quantile Newsvendor rule. Cache the exact computed result in `backend/artifacts/gut_vs_ai_backtest.json` so production serves real numbers without requiring the raw 33 MB parquet in memory.
- **Variance-pooled daily quantiles (caught by backtest!):** Simply summing 24 hourly P10 and P90 forecasts overstated daily spread by ~√24, causing 42.19% waste and −2.2% savings on the first real run. Switching to variance-pooled half-spreads with mild intra-day correlation (`rho=0.08`) achieved **90.53% daily empirical P10–P90 coverage** and cut total spoilage + stockout cost by **47.4% (₹3,070,447 saved over 59 days)**.
- **Monte Carlo:** "Simulate Tomorrow 1,000 Times" samples 1,000 demand realizations from a fitted asymmetric distribution calibrated directly to each SKU's pooled `[P10, P50, P90]` XGBoost forecast quantiles (using two-piece split-normal sampling clipped at 0), returning stockout probability, expected waste, and expected profit across candidate stock levels.

## ADR-012: Typed Copilot Tool Registry (Shared Single Source of Truth)
- **Decision:** Wrap every Milestone 2 capability (`get_forecast`, `explain_forecast`, `get_inventory`, `get_alerts`, `create_restock_plan`, `run_what_if`, `run_monte_carlo`, `get_gut_vs_ai`) as a clean, typed Python function registered with a JSON Schema (OpenAI/Groq/Gemini function-calling compatible) in `backend/app/services/copilot_tools.py`. Milestone 4's LLM Copilot will call ONLY these tools and never invent numbers.
