# QuickStock AI — Launch Kit

Everything below uses **only real, measured numbers** from `docs/METRICS.md` and `backend/artifacts/*.json` (**SYNTHETIC** data, clearly disclosed).

---

## 1. LinkedIn Post (Ready to Copy & Paste)

Big companies like Amazon and Blinkit have entire demand-forecasting teams.
India's neighborhood kirana stores have… gut feeling: *"Diwali tomorrow, order +30% extra of everything."*

The problem? A festival does **not** lift every item equally. Sweets spike +85%. Puja items surge +120%. Milk rises +15%. Instant noodles actually drop −22%.

So I built **QuickStock AI** — an explainable, end-to-end demand forecasting and smart inventory platform for small retailers and dark stores.

What makes it different:
- **Ranges, not blind guesses:** Quantile XGBoost predicts P10, P50, and P90 bands (`86.75%` hourly coverage; `90.53%` daily variance-pooled coverage).
- **Plain-English "WHY":** `shap.TreeExplainer` turns math into sentences a shopkeeper actually understands.
- **Cost-aware restocking:** Newsvendor math keeps perishable milk lean while buffering shelf-stable chips — ranked by ₹ at risk.
- **Simulate Tomorrow 1,000×:** Vectorized Monte Carlo shows exact stockout odds and profit-optimal stock levels.
- **Multilingual Kirana Copilot:** Voice-enabled (EN / हिंदी / తెలుగు) assistant strictly grounded in backend tools so it never invents numbers.

Real numbers on **SYNTHETIC** data (10 stores × 60 SKUs × 18 months = 7.89M hourly rows, strictly unseen 60-day test split incl. Diwali 2026):
- **25.9% lower WAPE** vs seasonal naive baseline (`65.66%` → `48.66%`)
- **24.6% lower WAPE** on festival days (`62.74%` → `47.28%`)
- **47.4% less spoilage + stockout loss** vs flat +30% gut rule across 35,400 store-item-days (**₹30.7L saved**) — **38.2%** less spoilage cost & **52.1%** less stockout cost!

Honest engineering moment: My first backtest *lost* money (−2.2%, 42% waste) because summing 24 hourly P90s overstated daily uncertainty by ~√24. Fixing it with variance pooling (`rho=0.08`) turned it into 47.4% savings.

Stack: Next.js 15, TypeScript, Tailwind, Recharts, Leaflet · FastAPI, SQLAlchemy, PostgreSQL · XGBoost, SHAP · Docker, GitHub Actions (`39/39` pytest passing, `76.98%` coverage).

Try the live demo (1-click, no signup): <YOUR-VERCEL-URL>
Source code: https://github.com/sanjanayadav-cmd/quickstock-ai

Feedback from ML engineers, founders, and retail folks welcome!
#MachineLearning #ExplainableAI #FullStack #FastAPI #NextJS #XGBoost #SHAP #RetailTech #India #PortfolioProject

---

## 2. 60-Second Demo Video Script

- **0:00–0:08 (Hook — phone screen on Landing):** *"Big retail chains have forecasting teams. Small kiranas guess '+30% on Diwali.' QuickStock AI fixes that in one tap."*
- **0:08–0:18 (One-click Demo → Dashboard):** Tap **Try Live Demo**. Show the P10–P90 forecast band, live simulated orders, stockout countdown cards, and click a store on the **India Leaflet map**.
- **0:18–0:28 (Explain page):** Switch to `/explain`. Show the SHAP waterfall turning into plain English (*"Christmas boosts sweets +55%"*).
- **0:28–0:38 (What-If + Gut vs AI):** Drag the rain & festival sliders on `/what-if`, then flash `/gut-vs-ai` showing **47.4% cost saved (₹30.7L)** and drag the **1,000× Monte Carlo** stock slider.
- **0:38–0:52 (Kirana Copilot — Signature Moment):** Open `/copilot`. Show the **Morning Briefing**, switch to **हिंदी** or **తెలుగు**, tap the pulsing **voice orb**, ask *"Why will milk run out tomorrow?"* — show the live SHAP card + `Based on:` grounding line.
- **0:52–1:00 (Close):** Flash `/stats`, GitHub Actions green badge, and live URL. *"Synthetic data honestly labeled, real metrics, open source on GitHub."*

---

## 3. Resume Bullets (Copy-Ready, Only Real Measured Numbers)

- Built **QuickStock AI**, an end-to-end explainable demand-forecasting and smart-inventory platform (**Next.js 15, FastAPI, XGBoost, SHAP, PostgreSQL**) across a deterministic synthetic dataset of **7.89M hourly rows** (10 Indian stores × 60 SKUs × 18 months).
- Trained point and P10/P50/P90 quantile XGBoost models (`4.17 MB` artifacts) on a leak-free 60-day future holdout (`864,000` rows incl. Diwali 2026), cutting **WAPE by 25.9%** vs seasonal naive (`65.66%` → `48.66%`) and **24.6%** on festival days (`62.74%` → `47.28%`) with **86.75%** hourly band coverage.
- Caught and resolved hourly-quantile over-summing using variance-pooled daily bands (`rho=0.08`, **90.53%** coverage), pairing them with Newsvendor optimization (`CR = Cu/(Cu+Co)`) to reduce total spoilage + stockout loss by **47.4% (₹30.7L saved)** across **35,400** unseen store-item-days (**−38.2%** spoilage cost, **−52.1%** stockout cost).
- Engineered a **multilingual tool-using AI Copilot** (EN/HI/TE + Web Speech API) behind a swappable Groq/Gemini `LLMProvider` interface with deterministic fallback, prompt-injection defense, rate limiting, and mandatory tool grounding; shipped Docker Compose, GitHub Actions CI, and **39 pytest tests (76.98% coverage)**.

---

## 4. 2-Minute Interview Pitch

"I built QuickStock AI to solve a very concrete Indian retail problem: big chains have forecasting teams, while neighborhood kirana stores guess — *'festival tomorrow, stock +30% extra of everything.'* That causes empty shelves on peak evenings and spoiled milk after overestimated holidays, because a festival lifts sweets by 85% while actually dipping instant food by 22%.

I started with a leak-free ML pipeline over 7.89 million synthetic hourly rows across 10 stores and 60 SKUs. Instead of predicting one fragile number, I trained compact quantile XGBoost models — 4.17 MB total so they run effortlessly on free-tier hosting — giving P10, P50, and P90 ranges. Strictly on an unseen 60-day future split containing Diwali 2026, XGBoost cut WAPE from 65.66% to 48.66%.

The part I'm proudest of happened in the Gut vs AI backtest. My first run actually *lost* money because simply summing 24 hourly P90s inflated daily uncertainty by root-24. Replacing that with variance-pooled daily bands calibrated coverage to 90.53% and paired with Newsvendor critical-ratio math cut total spoilage and stockout loss by 47.4% — over ₹30.7 lakh saved across 35,400 store-item-days.

On top of that, I built a Next.js 15 frontend with a live India map, SHAP waterfall explanations in plain English, What-If sliders, a 1,000-trial Monte Carlo risk meter, and a multilingual Kirana Copilot in English, Hindi, and Telugu with voice support. The Copilot can only answer from 8 typed backend tools, refuses to invent numbers for unknown SKUs, defends against prompt injection, and degrades gracefully to a deterministic router if the LLM API is down. It's containerized with Docker, tested in GitHub Actions at 76.98% coverage, and live-demo ready with one click."
