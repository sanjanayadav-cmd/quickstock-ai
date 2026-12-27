<div align="center">

# QuickStock AI

**Explainable demand forecasting & smart inventory for small retailers, kirana stores, and dark stores in India — with a multilingual AI copilot.**

*"Big companies have forecasting teams. Small shops have nothing. QuickStock tells a shopkeeper what to stock tomorrow, with a range instead of one number, explains WHY in plain language, and talks to them in their own language."*

[![CI](https://github.com/sanjanayadav-cmd/quickstock-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/sanjanayadav-cmd/quickstock-ai/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-violet.svg)](LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](backend/requirements.txt)
[![Next.js 15](https://img.shields.io/badge/Next.js-15.5-000000?logo=nextdotjs)](frontend/package.json)
[![XGBoost](https://img.shields.io/badge/ML-XGBoost%20Quantiles-06b6d4)](docs/METRICS.md)
[![SHAP](https://img.shields.io/badge/Explainability-SHAP-10b981)](docs/HOW_IT_WORKS.md)
[![Data: Synthetic](https://img.shields.io/badge/Data-SYNTHETIC-f59e0b)](docs/DECISIONS.md)

**Live Demo:** *(add your Vercel URL after following [`docs/DEPLOY.md`](docs/DEPLOY.md))* · **API Docs:** `<your-render-url>/docs`

</div>

> **Honest Data Notice:** All store sales, live order feeds, and backtest rupee figures in this demo are generated deterministically from a **SYNTHETIC** simulator (`backend/ml/generate_data.py`, `seed=42`). Every accuracy and savings number in this README and UI comes directly from real code output saved in [`docs/METRICS.md`](docs/METRICS.md).

---

## Why This Exists

Small shopkeepers in India stock by gut feeling — *"festival tomorrow, order +30% extra of everything."* That causes empty shelves on peak evenings and spoiled milk after overestimated holidays. A festival does **not** lift every item equally: on Diwali, sweets surge `+85%` and puja items `+120%`, while instant food dips `−22%` and milk only rises `+15%`. QuickStock tells the shopkeeper **which items**, **how much**, **in which store**, **why**, and **how risky** each choice is.

---

## Architecture

```mermaid
flowchart LR
    U["Shopkeeper / Recruiter<br/>(Phone or Desktop)"] --> FE["Next.js 15 Frontend<br/>Vercel · Glassmorphism UI<br/>Recharts · Leaflet · Ctrl+K"]
    FE -->|REST + JWT| API["FastAPI Backend<br/>Render · Python 3.11<br/>Rate Limit · Structured Logs"]

    API --> ML["XGBoost Engine<br/>Point + P10 / P50 / P90<br/>4.17 MB artifacts"]
    API --> SHAP["SHAP TreeExplainer<br/>Plain-English Reasons"]
    API --> LOGIC["Product Logic Tools<br/>Newsvendor · What-If<br/>1,000x Monte Carlo · CSV"]
    API --> COPILOT["Kirana Copilot<br/>EN / HI / TE + Voice<br/>Guardrails + Rate Cap"]

    COPILOT --> LLM["Swappable LLMProvider<br/>Groq / Gemini / Deterministic"]
    COPILOT --> MSG["MessagingProvider<br/>WebChat (ON) · WA/TG (OFF)"]
    COPILOT --> LOGIC
    COPILOT --> OM["Open-Meteo Weather<br/>(Free, No API Key)"]

    API --> DB["SQLAlchemy 2.0<br/>Neon PostgreSQL (Prod)<br/>SQLite (Local)"]
```

---

## Key Features

- **Range Forecasts (Not One Blind Guess):** Quantile XGBoost outputs **P10, P50, and P90** intervals with variance-pooled daily aggregation.
- **Plain-English SHAP Explainability:** Every forecast shows top push/pull factors translated for shopkeepers (no ML jargon).
- **Cost-Aware Restock Plan:** Newsvendor critical ratio `CR = Cu / (Cu + Co)` keeps perishable milk conservative and buffers shelf-stable chips, ranked by INR at risk.
- **What-If Scenario Lab:** Interactive sliders for demand shocks, rainfall, supplier delays, and festival toggles.
- **Simulate Tomorrow 1,000×:** Split-normal Monte Carlo calibrated to `[P10, P50, P90]` shows stockout probability and profit-optimal stock.
- **Gut vs AI Backtest:** Real 59-day unseen comparison against a typical flat `+30%` festival rule.
- **Kirana Copilot (Signature Feature):** Floating drawer + full-screen `/copilot` with tool-grounded answers (never invents numbers), rich in-chat charts/tables, **Morning Briefing**, action buttons, and **Web Speech API voice orb** in **English, हिंदी, and తెలుగు**.
- **CSV Auto-Mapping Upload:** Drop any store CSV to auto-map headers and get an instant 7-day range forecast.
- **Production Essentials:** One-click Demo Manager JWT login, live order simulator, `react-leaflet` 10-store India map, `Ctrl+K` palette, cold-start wake-up screen, privacy-friendly `/stats` counter, Docker Compose, and GitHub Actions CI.

---

## Real Measured Metrics (`SYNTHETIC` data)

Evaluated strictly on an **unseen 60-day future holdout** (`2026-10-26` → `2026-12-24`, `864,000` hourly rows including **Diwali 2026**). Never random-split. Full report: [`docs/METRICS.md`](docs/METRICS.md).

| Model | WAPE (%) | MAPE (`actual >= 1`) | MAE (units/hr) | RMSE (units/hr) |
| --- | ---: | ---: | ---: | ---: |
| Seasonal Naive (`same hour last week`) | 65.66% | 79.81% | 1.6742 | 2.7567 |
| **XGBoost Point (`reg:squarederror`)** | **48.66%** | **56.27%** | **1.2408** | **1.9625** |
| XGBoost Median (`P50 quantile`) | 50.08% | 51.37% | 1.2770 | 2.1338 |

- **Overall WAPE reduction vs Naive:** **`17.00` pts (`25.9%` relative error reduction)**
- **Festival days WAPE:** `62.74%` (naive) → **`47.28%`** (XGBoost, **`24.6%` relative reduction**)
- **Quantile calibration:** **`86.75%`** hourly P10–P90 coverage (`86.12%` on active hours); **`90.53%`** daily variance-pooled coverage (`rho=0.08`)
- **Total model artifacts:** **`4.17 MB`** (loads fast on free-tier hosting)

---

## Gut vs AI Backtest Results (`35,400` unseen store-item-days)

| Metric (59 days, incl. Diwali 2026) | Gut Rule (`+30%` flat on festivals) | QuickStock AI | Impact |
| --- | ---: | ---: | ---: |
| Spoilage Cost (INR) | ₹21,97,785 | **₹13,59,247** | **−38.2%** |
| Stockout Cost (INR) | ₹42,80,573 | **₹20,48,665** | **−52.1%** |
| **Total Spoilage + Stockout Loss** | ₹64,78,358 | **₹34,07,911** | **₹30,70,447 saved (47.4%)** |
| Stockout Event Rate | 40.41% | **22.31%** | −18.1 pts |
| Stockout % (volume) | 7.35% | **6.17%** | −1.18 pts |
| Waste % (volume) | 11.44% | 15.48% | +4.04 pts *(buffers cheap chips, leans milk)* |
| **Festival Days Cost Saved** | — | — | **₹6,61,561 saved (47.2%)** |

> **Engineering catch recorded honestly:** Naive summing of 24 hourly P10/P90 forecasts overstated daily uncertainty by ~√24 (`42.19%` waste, `−2.2%` savings). Switching to variance-pooled daily bands (`rho=0.08`) fixed calibration to `90.53%` and unlocked `47.4%` cost savings. See [`docs/DECISIONS.md`](docs/DECISIONS.md) (ADR-011).

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | Next.js 15.5 (App Router), TypeScript, Tailwind CSS, Framer Motion, Recharts, `react-leaflet`, `cmdk`, Sonner |
| **Backend** | FastAPI (Python 3.11), SQLAlchemy 2.0, Pydantic v2, `PyJWT`, `bcrypt`, `httpx`, `pytest` (`76.98%` coverage) |
| **ML & Explainability** | `pandas`, `numpy`, `XGBoost` (point + quantile), `scikit-learn`, `SHAP` (`TreeExplainer`), `joblib` |
| **AI Copilot** | Swappable `LLMProvider` (Groq / Gemini function calling + deterministic EN/HI/TE fallback), Web Speech API |
| **Data & Weather** | Synthetic 10×60×18m generator, curated Indian festival calendar JSON, Open-Meteo (free, no key) |
| **Database & DevOps** | PostgreSQL (Neon prod) / SQLite (local), Docker + Compose, GitHub Actions CI, Vercel + Render |

---

## Local Run Instructions

### Option A — Manual (Recommended for development)

```bash
# 1. Clone repo & copy env template
git clone https://github.com/sanjanayadav-cmd/quickstock-ai.git
cd quickstock-ai
cp .env.example .env

# 2. Backend (FastAPI + ML API on http://localhost:8000)
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest --cov=app --cov=ml --cov-fail-under=70
uvicorn app.main:app --reload --port 8000

# 3. Frontend (Next.js on http://localhost:3000)
cd ../frontend
npm ci --legacy-peer-deps
npm test && npm run typecheck && npm run dev
```

### Option B — Docker Compose

```bash
docker compose up --build
# Frontend: http://localhost:3000   |   API Docs: http://localhost:8000/docs
```

---

## Honest Limitations

- **Synthetic data:** Real retail POS data has stockout censoring, barcode errors, supplier MOQ constraints, and local competitor promotions.
- **Hourly granularity:** Single-hour Poisson counts of 1–4 units carry irreducible noise, so hourly WAPE (`48.66%`) is naturally higher than daily/weekly WAPE.
- **External weather uncertainty:** Open-Meteo forecasts can miss sudden storms; production teams should refresh forecasts intraday.
- **Channel scope:** WebChat is active; WhatsApp (Twilio) and Telegram adapters stay **OFF by default** behind env flags (`ADR-008`).
- **Free-tier cold starts:** Render sleeps when idle; mitigated by `/keep-alive` + UptimeRobot and a friendly wake-up banner.

---

## Scaling Plan (Startup → Production)

1. **Redis Cache Layer:** Cache store-level 24h forecasts, SHAP explanations, and Morning Briefings (TTL 5–15 min) for sub-50ms p95 latency.
2. **Kafka Event Streaming:** Ingest real-time POS scans and quick-commerce orders into Kafka/Redpanda topics to update inventory and stockout countdowns live.
3. **Model Registry & Automated Retraining:** Store versioned XGBoost artifacts in MLflow / S3 with weekly drift monitoring (PSI + rolling WAPE) and canary promotion.
4. **Multi-Tenant PostgreSQL:** Partition `sales_hourly` by month & `tenant_id` with Row-Level Security (RLS) so thousands of retailers share one cluster safely.
5. **Horizontal Load Balancing & Worker Queue:** Run FastAPI stateless behind a load balancer; offload heavy CSV backtests, SHAP batches, and retraining to Celery/RQ workers.

---

## Documentation

- [`docs/DEPLOY.md`](docs/DEPLOY.md) — Step-by-step Neon + Render + Vercel + UptimeRobot deployment guide & phone checklist
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — System design, DB schema, API surface, security & guardrails
- [`docs/HOW_IT_WORKS.md`](docs/HOW_IT_WORKS.md) — Quantiles, variance pooling, Newsvendor, SHAP, Monte Carlo & Copilot in simple words
- [`docs/METRICS.md`](docs/METRICS.md) — Exact real evaluation output
- [`docs/DECISIONS.md`](docs/DECISIONS.md) — Architecture Decision Records (ADR-001 to ADR-013)
- [`docs/INTERVIEW_QA.md`](docs/INTERVIEW_QA.md) — 50 project-specific interview questions & crisp answers
- [`docs/LAUNCH.md`](docs/LAUNCH.md) — LinkedIn post, 60-second demo script, resume bullets & 2-minute pitch
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — How to contribute

### Suggested GitHub Topics
`demand-forecasting` `xgboost` `shap` `explainable-ai` `inventory-optimization` `fastapi` `nextjs` `retail-tech` `india` `ai-copilot` `quantile-regression` `monte-carlo` `newsvendor` `full-stack` `portfolio-project`
