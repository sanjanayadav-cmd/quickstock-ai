# QuickStock AI — 50 Project-Specific Interview Questions & Answers

Every answer references the **real code, architecture, and measured metrics** in this repository (`docs/METRICS.md`, `backend/`, `frontend/`).

---

## A. Product, Problem & Business Judgment (1–8)

1. **Why not just use Excel?**
   Excel can compute moving averages, but it breaks down when combining 10 stores × 60 SKUs × 13,152 hours (`7.89M` rows), nonlinear rain/festival/promo interactions, quantile intervals (`P10/P50/P90`), per-prediction SHAP explanations, Monte Carlo simulations, and a voice-enabled copilot. Small shopkeepers won't maintain 600 Excel tabs — they need one screen and plain English.

2. **What is the core insight behind QuickStock AI?**
   A festival does not lift every item equally. In our Indian festival calendar (`backend/data/festivals.json`), Diwali lifts sweets `+85%` and puja `+120%` while dipping instant food `−22%` and fresh produce `−18%`. Replacing the flat `"+30% on festival days"` gut rule with SKU-specific quantile forecasts cut total spoilage + stockout loss by **47.4% (₹30,70,447 saved over 59 unseen days)**.

3. **How do you make a non-technical shopkeeper trust the forecast?**
   Three ways: (1) show a **range** (`P10–P90`) instead of a falsely precise single number, (2) show plain-English **SHAP reasons** (*"Christmas boosts sweets ~+55%, +0.49 units"*), and (3) show the transparent **Gut vs AI** backtest proof plus an always-visible `Based on:` line in Copilot.

4. **Why is Demo Mode so important?**
   Recruiters decide within 30 seconds on a phone. `POST /auth/demo` issues a real `DEMO`-role JWT with zero signup wall, pre-loaded with 10 stores, 60 SKUs, and auto-seeded live orders.

5. **Why is waste % slightly higher for AI (15.48%) than Gut (11.44%) in your backtest?**
   Great honesty question! That's textbook Newsvendor math. Cheap, shelf-stable snacks/soaps have tiny holding cost (`3%` of cost/day), so buffering them prevents expensive lost sales — slashing **stockout cost by 52.1%** (₹42.8L → ₹20.5L) while keeping expensive perishables (milk, curd) lean — slashing **spoilage cost by 38.2%** (₹22.0L → ₹13.6L). Net result: **47.4% less total rupee loss**.

6. **How do you handle the "cold start" problem for a brand-new shop with no history?**
   Two paths: (1) use our category/store-format priors until enough sales accumulate, and (2) our `POST /upload-forecast` CSV endpoint auto-maps arbitrary headers (`sale_date`, `qty`, `product`) and runs an EWMA + weekday-profile forecaster immediately with as few as 3 rows.

7. **Why did you keep WhatsApp and Telegram OFF by default?**
   External messaging APIs can be blocked, require webhook tunnels/approvals, and incur sandbox friction. Designing a channel-agnostic `MessagingProvider` interface (`backend/app/services/messaging.py`) with `WebChatProvider` as primary keeps the product 100% functional today while letting WhatsApp/Telegram turn on later via env flags (`ADR-008`).

8. **Why label data `SYNTHETIC` everywhere?**
   Engineering credibility. Never present simulated numbers as real customer data. Every footer, landing badge, API response (`"data_label": "SYNTHETIC"`), and doc states it honestly.

---

## B. Data Engineering & Feature Engineering (9–16)

9. **Walk through your synthetic data generator (`backend/ml/generate_data.py`).**
   Vectorized NumPy builds 10 stores × 60 SKUs × 548 days × 24 hours = `7,891,200` rows (`seed=42`). It multiplies base demand by hourly shape, weekend, salary day, festival lift (with pre/post decay), monsoon rain, temperature, and promos, then draws Gamma-Poisson (overdispersed count) noise and zeros out closed kirana hours.

10. **Why Gamma-Poisson noise instead of Gaussian (`np.random.normal`)?**
    Real hourly store sales are non-negative integers with occasional sudden spikes (variance > mean). Gaussian noise produces negative sales and understates peak variance.

11. **Why generate 18 months ending December 2026?**
    It places **Diwali 2025** inside training and **Diwali 2026** inside the strictly unseen 60-day future test split — proving the model genuinely learned festival lifts across separate years.

12. **How did you prevent data leakage in `features.py`?**
    Every lag (`lag_1`, `lag_24`, `lag_48`, `lag_168`) and rolling feature (`rolling_mean_24`, `rolling_std_24`, `rolling_mean_168`) is computed strictly *after* `.shift(1)` per `(store_idx, item_idx)` group, sorted chronologically.

13. **Why encode hour and day-of-week with `sin` and `cos`?**
    Numerically, hour `23` and hour `0` look 23 units apart even though they are adjacent. Mapping them onto a unit circle `(sin(2πh/24), cos(2πh/24))` preserves circular continuity.

14. **How did you keep the Git repo small with 7.89M rows?**
    `backend/data/raw/sales_hourly.parquet` (`33.43 MB`) is gitignored and reproduced deterministically via `python -m ml.generate_data`. Only a 14-day `serving_snapshot.parquet` (`0.21 MB`) is committed so `lag_168` works online with tiny RAM.

15. **What bug did pandas 3.1 emit and how did you fix it?**
    `DatetimeIndex.dayofweek` triggered a `Pandas4Warning` deprecation; we replaced it with `day_of_week` in both `generate_data.py` and `model_store.py`.

16. **How would you handle stockout censoring with real POS data?**
    If milk sold out at 6 PM, recorded sales show `0` after 6 PM — not zero demand. In production we'd flag zero-stock hours via inventory snapshots and impute or weight them during training.

---

## C. Machine Learning, Evaluation & Statistics (17–28)

17. **Why use a time-based split instead of `train_test_split(..., shuffle=True)`?**
    Random splitting lets the model train on Tuesday to predict Monday — classic temporal leakage yielding fake accuracy. Holding out the final 60 days (`864,000` rows) faithfully simulates production forecasting.

18. **Why report both WAPE and MAPE?**
    Hourly retail has many `0`-unit hours (closed shops, slow SKUs). Standard MAPE divides by `0` and explodes. **WAPE** (`sum(|y−ŷ|)/sum(y)`) handles zeros cleanly (naive `65.66%` → XGBoost `48.66%`, `-25.9%` relative), and we report MAPE strictly on `actual >= 1` (`79.81%` → `56.27%`).

19. **Why is your hourly WAPE 48.66% — isn't that high?**
    No, because predicting an exact single-hour Poisson count of 1–4 units has huge irreducible random noise. Even a theoretical oracle predicting the exact true mean $\lambda$ gets ~35–45% hourly WAPE on low counts. Daily aggregation cancels much of that noise, which is why our daily Gut vs AI policy cut costs by **47.4%**.

20. **Why XGBoost instead of Prophet or LSTM?**
    Prophet fits one model per series (600 separate models for 10×60 SKUs!) and misses cross-SKU patterns. LSTMs require heavier GPU/CPU compute and are harder to explain. One global XGBoost model with `tree_method="hist"` learns across all 600 series, trains in ~5 min, outputs **4.17 MB** artifacts, and works natively with `shap.TreeExplainer`.

21. **How do you prevent quantile crossing (`p10 > p50` or `p50 > p90`)?**
    Separate quantile regressors can occasionally cross. We post-process monotonically: `p50 = max(p50, p10)` and `p90 = max(p90, p50)`, and clip at `0.0`.

22. **Explain the variance-pooling bug you caught in `backtest.py`.**
    My first real backtest summed 24 hourly P10 and P90 values directly, producing `42.19%` waste and `−2.2%` savings! Because hourly noise cancels out across a day, summing spreads overstated uncertainty by ~√24. Pooling half-spreads with mild intra-day correlation (`rho=0.08`) restored honest **`90.53%`** daily coverage and unlocked **`47.4%` cost savings**.

23. **How well calibrated are your P10–P90 bands?**
    Target is ~80%. Measured on 864,000 unseen hourly rows: **`86.75%`** all hours (`86.12%` on `actual >= 1`), slightly conservative because Poisson counts cluster at integers (`0`, `1`, `2`). Daily pooled coverage is **`90.53%`**.

24. **Why save models in native XGBoost `.json` instead of Python `pickle`?**
    `pickle` executes arbitrary code on load (security risk) and breaks across Python/library versions. Native `.json` is safe, inspectable, portable, and compact (`0.76–1.56 MB` each).

25. **What if the weather forecast from Open-Meteo is wrong?**
    First, weather is just one feature among 30 — lag/rolling trends anchor the forecast so a weather miss doesn't break everything. Second, `what-if` lets managers override rainfall manually. Third, in production we'd re-poll Open-Meteo intraday and use ensemble weather forecasts.

26. **How does your Monte Carlo simulator work (`monte_carlo.py`)?**
    It fits a two-piece split-normal distribution directly to `[P10, P50, P90]` (`σ_low = (P50-P10)/1.2816`, `σ_high = (P90-P50)/1.2816`), draws `1,000` vectorized integer-rounded demand outcomes, clips at `0`, and computes stockout probability, expected waste, and net profit across candidate stock levels.

27. **How does the Newsvendor critical ratio work (`restock_planner.py`)?**
    `CR = Cu / (Cu + Co)`. `Cu` = stockout cost (margin + churn penalty); `Co` = unit cost × perishability spoilage fraction (`85%` for ≤2-day shelf life, `3%` for >60 days). Milk gets `CR ≈ 0.18–0.30` (lean order); chips get `CR ≈ 0.85` (buffer up).

28. **How do you convert SHAP values to plain English without repeating `"hour"` twice?**
    In `explainer.py`, we sum the SHAP contributions of cyclical pairs (`hour_sin` + `hour_cos` → single `hour` entry; `dow_sin` + `dow_cos` → single `day_of_week` entry), rank by `|shap|`, and pass each through unit-tested sentence formatters.

---

## D. Kirana Copilot, LLMs & Hallucination Prevention (29–37)

29. **How do you prevent the LLM from hallucinating numbers?**
    Five layers: (1) strict system prompt forbidding ungrounded numbers, (2) mandatory tool-calling against our 8 typed JSON-Schema tools (`copilot_tools.py`), (3) low temperature (`0.0` for routing, `0.1` for synthesis), (4) explicit missing-SKU refusal (tested against *"iPhone 17"*), and (5) mandatory `based_on` tool attribution on every reply.

30. **What happens if Groq or Gemini API is down or out of free-tier quota?**
    `copilot_service.py` checks `LLM_DAILY_CALL_CAP` (`200/day`) and wraps both `plan_tool_calls` and `synthesize_answer` in safe fallback handlers pointing to `DeterministicToolRouterProvider`, which routes EN/HI/TE queries straight to the real backend tools with zero external API dependency.

31. **How do you defend against prompt injection?**
    Control-character sanitization, 600-character input cap, regex injection detection blocking role/prompt-override/fake-number requests, hardened system prompt framing user text as untrusted data, and server-side tool execution restricted strictly to the 8 allowlisted tool names.

32. **Why put Groq and Gemini behind an `LLMProvider` ABC?**
    Vendor lock-in protection. Swapping providers or models is a 2-line env-var change (`LLM_PROVIDER`, `LLM_MODEL`), and tests never hit paid external APIs.

33. **How does voice mode work without paid speech APIs?**
    It uses the browser's built-in **Web Speech API** (`SpeechRecognition` for STT, `speechSynthesis` for TTS) tuned to `en-IN`, `hi-IN`, and `te-IN`, with an animated pulsing orb and graceful fallback to text if unsupported.

34. **What does the Morning Briefing do?**
    `GET /copilot/briefing` fetches tomorrow's Open-Meteo weather (3.5s timeout + fallback), checks `festivals.json`, calls `create_restock_plan` + `get_alerts`, and renders top 5 restock ranges, items to skip, and one risk warning as the first daily message.

35. **How do you handle Hindi & Telugu queries when the user doesn't pick the language?**
    `detect_language()` checks Unicode Devanagari (`U+0900–U+097F`) for Hindi and Telugu (`U+0C00–U+0C7F`) for Telugu, plus multilingual keyword maps (`दूध`/`పాలు` → `SKU001`).

36. **Why return structured `cards` and `actions` alongside text?**
    A shopkeeper shouldn't read a wall of numbers in chat. Structured payloads let the React frontend render live Recharts bands, SHAP bars, Monte Carlo risk meters, and clickable CSV-export buttons right inside the reply.

37. **How do you test an LLM feature deterministically in CI?**
    `test_copilot.py` runs against `DeterministicToolRouterProvider` and asserts exact tool selection (`explain_forecast`, `run_what_if`, `create_restock_plan`), unknown-SKU refusal, injection blocking, EN/HI/TE routing, and channel flags — zero network flakiness or API cost.

---

## E. Backend, Security, Frontend & Deployment (38–50)

38. **Why direct `bcrypt` instead of `passlib`?**
    `passlib` breaks on Python 3.13 + modern `bcrypt` 4.x/5.x (`AttributeError: module 'bcrypt' has no attribute '__about__'`). Calling `bcrypt.hashpw`/`checkpw` directly is cleaner, faster, and future-proof (`ADR-009`).

39. **How does RBAC prevent privilege escalation on signup?**
    `POST /auth/register` always hardcodes `role=UserRole.MANAGER.value` — never accepting `role` from client JSON. `GET /admin/status` uses `Depends(require_roles(UserRole.ADMIN))`, returning `403` to `DEMO` and `MANAGER`.

40. **Why did you run `TestClient(app)` inside a `with` fixture in pytest?**
    Without `with TestClient(app) as c:`, FastAPI skips its `lifespan` startup hook — which caused `/health` to report `"degraded"` in our very first test run. The context manager mirrors production startup exactly.

41. **How does FastAPI stay within Render's free 512 MB RAM?**
    Compact `float32` models (`4.17 MB` total), 14-day snapshot (`0.21 MB`) instead of the full `33.43 MB` raw parquet, single shared `ModelStore` loaded once at startup, and vectorized batch predictions for `/inventory`.

42. **What `.gitignore` bug almost broke Vercel deployment?**
    The default Python `.gitignore` had an unanchored `lib/` rule, which silently ignored `frontend/src/lib/` (`api.ts` and `utils.ts`). Adding `!frontend/src/lib/` and committing those files fixed it immediately.

43. **How did you fix the `next@15.2.4` security warning?**
    Upgraded directly to patched **`next@15.5.12`**, re-ran `tsc --noEmit` and `next build`, and verified all 12 routes returned expected HTTP codes (`200` / `404`).

44. **Why dynamic import `react-leaflet` with `ssr: false`?**
    Leaflet references `window` on module import, which crashes Next.js server-side rendering. Wrapping `store-heatmap-inner.tsx` in `next/dynamic(..., { ssr: false })` with a skeleton loader eliminates SSR crashes cleanly.

45. **How does `/stats` stay privacy-friendly?**
    `UsageCounter` stores only 4 integer rows (`visits`, `demo_logins`, `copilot_questions`, `csv_uploads`) — zero IP addresses, emails, session IDs, or cookies.

46. **How do you prevent free-tier cold starts from hurting recruiter UX?**
    Three layers: (1) lightweight `GET /keep-alive` pinged every 5 min by UptimeRobot, (2) prerendered static Landing page using real bundled `metrics.json` (loads in <1s even if backend sleeps), and (3) a friendly `"Waking up the server..."` banner.

47. **What structured observability is built in?**
    `middleware.py` emits single-line JSON logs with `request_id`, `method`, `path`, `status`, and `duration_ms`, plus attaches `X-Request-ID`, `X-Response-Time-Ms`, `X-Content-Type-Options: nosniff`, and `X-Frame-Options: DENY`.

48. **What does your GitHub Actions CI pipeline enforce?**
    On every push and PR to `main`: backend Python 3.11 runs `pytest --cov-fail-under=70` (currently **76.98%** across 39 tests); frontend Node 20 runs `npm test` (3 checks), `tsc --noEmit`, and `next build`.

49. **Why is `DATABASE_URL` normalized from `postgres://` to `postgresql://`?**
    Some PaaS providers (including older Neon/Render templates) emit `postgres://`, while SQLAlchemy 2.x requires `postgresql://`. Normalizing in `db.py` prevents a classic deploy crash.

50. **How would you scale QuickStock AI to 10,000 real kirana stores?**
    Add **Redis** caching (forecasts/briefings, TTL 5–15 min), **Kafka/Redpanda** streaming POS events, **MLflow/S3** model registry with weekly drift checks (PSI + rolling WAPE), **multi-tenant partitioned PostgreSQL** with Row-Level Security, and stateless FastAPI pods behind a load balancer with Celery workers for retraining and bulk CSVs.
