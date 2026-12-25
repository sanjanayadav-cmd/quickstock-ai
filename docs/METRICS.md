# QuickStock AI — Model Evaluation Metrics

> **Data notice:** All figures below were produced on **SYNTHETIC** hourly retail sales data generated deterministically by `backend/ml/generate_data.py` (`seed=42`). Every number is real code output recorded in `backend/artifacts/metrics.json`.

- **Generated at (UTC):** `2026-12-25 05:16:23 UTC`
- **Dataset:** `10` stores × `60` items × `13,152` hours (`7,891,200` total rows)
- **Date span:** `2025-06-25 00:00:00` → `2026-12-24 23:00:00`
- **Train split (strictly past):** `2025-07-02 00:00:00` → `2026-10-25 23:00:00` (`6,926,400` rows available, `1,400,000` rows used for fitting)
- **Test split (strictly unseen future, 60 days):** `2026-10-26 00:00:00` → `2026-12-24 23:00:00` (`864,000` rows — includes **Diwali 2026**)
- **Training runtime:** `288.9s`

## 1. Overall Unseen Test Performance

> `MAPE` is computed on hours where `actual >= 1` unit (avoiding division by zero on closed/quiet hours). `WAPE` is computed over **all** hours (`sum(|y - ŷ|) / sum(y)`).

| Model | WAPE (%) | MAPE (%) | MAE (units/hr) | RMSE (units/hr) |
| --- | ---: | ---: | ---: | ---: |
| Seasonal Naive (`same hour last week`) | 65.66% | 79.81% | 1.6742 | 2.7567 |
| **XGBoost Point (`reg:squarederror`)** | **48.66%** | **56.27%** | **1.2408** | **1.9625** |
| XGBoost Median (`P50 quantile`) | 50.08% | 51.37% | 1.2770 | 2.1338 |

- **WAPE improvement vs Seasonal Naive:** **17.00 percentage points (25.9% relative error reduction)**

## 2. Festival Days vs Non-Festival Days (Unseen Test Set)

| Slice | Rows | Naive WAPE | XGBoost WAPE | Naive MAPE | XGBoost MAPE |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Festival days** | 144,000 | 62.74% | **47.28%** | 75.62% | **57.95%** |
| Non-festival days | 720,000 | 66.32% | **48.97%** | 80.68% | **55.92%** |

- **Festival-day WAPE reduction vs Naive:** **15.46 percentage points (24.6% relative)**

## 3. Quantile Forecast Range Calibration (P10 – P90)

| Metric | Target | Measured |
| --- | ---: | ---: |
| Empirical P10–P90 coverage (all test hours) | ~80.0% | **86.75%** |
| Empirical P10–P90 coverage (active hours, `actual >= 1`) | ~80.0% | **86.12%** |
| Mean interval width (P90 − P10, units/hr) | — | 4.272 |
| Below P10 rate | ~10.0% | 5.87% |
| Above P90 rate | ~10.0% | 7.38% |
| Pinball loss P10 / P50 / P90 | lower is better | 0.2172 / 0.6385 / 0.3615 |

## 4. Category Breakdown (Unseen Test Set)

| Category | Naive WAPE | XGBoost WAPE | Naive MAPE | XGBoost MAPE | Test Rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| dairy | 54.68% | 40.18% | 74.85% | 55.85% | 72,000 |
| fresh_produce | 56.89% | 41.81% | 77.39% | 58.35% | 72,000 |
| snacks | 60.70% | 43.63% | 79.46% | 57.78% | 72,000 |
| beverages | 61.96% | 46.52% | 77.91% | 57.50% | 72,000 |
| instant_food | 64.22% | 48.12% | 78.62% | 55.93% | 72,000 |
| bakery | 64.11% | 48.42% | 78.34% | 57.77% | 72,000 |
| staples | 70.15% | 52.09% | 82.91% | 58.70% | 72,000 |
| personal_care | 72.08% | 54.19% | 80.13% | 55.91% | 72,000 |
| ice_cream | 71.36% | 54.26% | 81.36% | 58.93% | 72,000 |
| sweets | 80.52% | 58.01% | 83.45% | 53.76% | 72,000 |
| household | 84.43% | 64.11% | 80.49% | 51.45% | 72,000 |
| puja | 90.73% | 65.89% | 84.92% | 51.54% | 72,000 |

## 5. Top XGBoost Features (Gain Importance)

| Feature | Importance |
| --- | ---: |
| `lag_24` | 0.2421 |
| `lag_168` | 0.2087 |
| `rolling_mean_24` | 0.1215 |
| `lag_48` | 0.1066 |
| `rolling_mean_168` | 0.0729 |
| `lag_1` | 0.0429 |
| `rolling_std_24` | 0.0339 |
| `hour` | 0.0205 |
| `hour_sin` | 0.0178 |
| `hour_cos` | 0.0175 |
| `is_weekend` | 0.0162 |
| `is_promo` | 0.0162 |

## 6. Serialized Model Artifact Sizes

| Artifact | Size (MB) |
| --- | ---: |
| `xgb_point.json` | 1.56 MB |
| `xgb_q10.json` | 0.76 MB |
| `xgb_q50.json` | 0.76 MB |
| `xgb_q90.json` | 0.76 MB |
| `serving_snapshot.parquet` | 0.21 MB |

## 7. Gut vs AI Backtest (Held-Out 59 Days, 35,400 Store-Item-Days)

- **Period:** `2026-10-27` → `2026-12-24` (includes **Diwali 2026**, `10` festival days)
- **Gut rule:** Trailing 7-day average daily demand; flat +30% on festival days across every item.
- **AI rule:** XGBoost P10–P90 quantile forecast scaled by each SKU's Newsvendor critical ratio CR = Cu/(Cu+Co).

| Metric | Gut Rule | QuickStock AI | Change |
| --- | ---: | ---: | ---: |
| Waste % (overall) | 11.44% | **15.48%** | +4.04 pts |
| Stockout % (overall) | 7.35% | **6.17%** | -1.18 pts |
| Spoilage + Stockout Cost (INR) | ₹6,478,358 | **₹3,407,911** | **₹3,070,447 saved (47.4%)** |
| Festival Days Waste % | 21.03% | **12.92%** | -8.11 pts |
| Festival Days Stockout % | 3.23% | **7.37%** | +4.14 pts |
| Festival Days Cost (INR) | ₹1,401,712 | **₹740,151** | **₹661,561 saved (47.2%)** |

- **Projected annualized savings (10 stores at measured daily rate):** **₹18,995,135 / year** (*SYNTHETIC data*)
