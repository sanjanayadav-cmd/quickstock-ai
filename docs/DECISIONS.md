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

## ADR-008: Channel-Agnostic Copilot (Planned for Milestone 4)
- **Decision:** Design a `MessagingProvider` interface with `WebChatProvider` (in-app voice + text) as primary. Optional `WhatsAppProvider` (Twilio sandbox) and `TelegramProvider` remain OFF by default behind env flags (`ENABLE_WHATSAPP_CHANNEL=false`, `ENABLE_TELEGRAM_CHANNEL=false`). The product works 100% with WebChat alone.
