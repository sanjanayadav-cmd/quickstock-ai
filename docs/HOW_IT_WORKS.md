# How QuickStock AI Works (In Plain Language)

No heavy math required — here is how every piece of QuickStock AI works under the hood.

## 1. Synthetic Retail Simulator (`backend/ml/generate_data.py`)
We don't have private store receipts, so we built a realistic simulator for **10 Indian stores** (6 neighborhood kiranas + 4 24/7 dark stores) selling **60 everyday items** across **18 months** (`7,891,200` hourly rows). Each hour combines:
- Store opening hours (kiranas sleep overnight; dark stores run 24/7)
- Time-of-day curves (milk peaks at morning, chips peak at evening)
- Weekends & salary week (1st–5th and month-end lift staples)
- Curated Indian festivals (`festivals.json`) — sweets jump `+85%` on Diwali while instant noodles dip `−22%`
- Monsoon rain (noodles/tea go up; ice cream drops) & promotions
- Gamma-Poisson random noise (real sales are spiky whole numbers, never smooth decimals)

## 2. Forecasting a Range, Not One Guess (`backend/ml/train.py`)
If I tell a shopkeeper *"you'll sell 100 milk pouches tomorrow"*, they still don't know if 110 is safe or risky. So QuickStock trains **4 compact XGBoost models**:
- **Point model:** best average prediction (`reg:squarederror`).
- **P10 (Low day):** only a 1-in-10 chance demand drops below this.
- **P50 (Typical day):** the middle outcome.
- **P90 (Busy day):** 9-in-10 chance demand stays below this.

We test strictly on the **final 60 unseen future days** (`864,000` rows, including Diwali 2026) — never a random split that leaks the future into training.

## 3. Variance Pooling (Why We Didn't Just Sum Hourly P90s)
Here's a neat statistical catch our real backtest uncovered: if a single hour's busy case is `+3` extra units, 24 hours do **not** all hit their worst case simultaneously! Random noise partially cancels out across the day. Simply adding 24 hourly P90s made our daily band far too wide (`42.19%` waste!).

Pooling half-spreads with mild intra-day correlation (`rho=0.08`) kept daily bands accurate (**`90.53%` empirical coverage**) and turned a `−2.2%` loss into **`47.4%` real cost savings**!

## 4. Cost-Aware Restocking — Newsvendor Rule (`restock_planner.py`)
Not all mistakes cost the same:
- **Unsold milk** (2-day shelf life) spoils → huge waste cost (`Co`).
- **Unsold chips** (120-day shelf life) sit safely on the shelf → tiny holding cost (`Co`).

So QuickStock calculates the **Critical Ratio**: `CR = Cu / (Cu + Co)`, where `Cu` is the cost of running out (lost profit + unhappy customer). Milk gets a low CR (order near the **low end** of P10–P90); chips get a high CR (order near the **high end**).

## 5. Plain-English SHAP (`explainer.py`)
Tree-based models can feel like black boxes. `shap.TreeExplainer` measures how much **each single clue** (Diwali lift, rain, last week's sales, promo) pushed the prediction up or down from the average. We merge cyclical `sin/cos` pairs back into one readable `"Hour of day"` row and translate each number into friendly English.

## 6. "Simulate Tomorrow 1,000 Times" (`monte_carlo.py`)
We take tomorrow's `[P10, P50, P90]` range, fit an asymmetric split-normal curve, and roll virtual dice **1,000 times** in NumPy. Counting how many simulated days beat your current shelf stock gives your exact **stockout probability** — and lets you slide stock levels to find the profit-maximizing sweet spot.

## 7. Zero-Hallucination Kirana Copilot (`llm_provider.py` + `copilot_service.py`)
A regular chatbot might cheerfully invent *"you'll sell 42 packets of milk."* QuickStock **forbids that**:
1. Guardrails block prompt injections, enforce a 600-character limit, and rate-limit traffic.
2. The LLM **must** call one of our 8 typed Python tools (`get_forecast`, `explain_forecast`, `run_what_if`, `run_monte_carlo`, `create_restock_plan`, etc.).
3. Answers are written **only** from the JSON those tools return, with a **`Based on:`** line underneath.
4. If the user asks about an item not in the catalog (like an iPhone) — or if the LLM API key is missing/capped — our deterministic router safely handles it and never guesses.
