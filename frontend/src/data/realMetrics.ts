import metricsData from "./metrics.json";
import backtestData from "./gut_vs_ai_backtest.json";

export const REAL_METRICS = metricsData;
export const REAL_BACKTEST = backtestData;

export const REPO_URL = "https://github.com/sanjanayadav-cmd/quickstock-ai";
export const LINKEDIN_URL = "https://www.linkedin.com/";

export const WAPE_REDUCTION_PCT = Number(
  (
    ((REAL_METRICS.overall.naive_baseline.wape_pct -
      REAL_METRICS.overall.xgboost_point.wape_pct) /
      REAL_METRICS.overall.naive_baseline.wape_pct) *
    100
  ).toFixed(1)
);

export const SPOILAGE_COST_REDUCTION_PCT = Number(
  (
    ((REAL_BACKTEST.overall.gut.spoilage_cost_inr -
      REAL_BACKTEST.overall.ai.spoilage_cost_inr) /
      REAL_BACKTEST.overall.gut.spoilage_cost_inr) *
    100
  ).toFixed(1)
);

export const STOCKOUT_COST_REDUCTION_PCT = Number(
  (
    ((REAL_BACKTEST.overall.gut.stockout_cost_inr -
      REAL_BACKTEST.overall.ai.stockout_cost_inr) /
      REAL_BACKTEST.overall.gut.stockout_cost_inr) *
    100
  ).toFixed(1)
);
