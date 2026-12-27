import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

test("real metrics snapshot is present and honestly labeled synthetic", () => {
  const metrics = JSON.parse(readFileSync(new URL("../../data/metrics.json", import.meta.url), "utf8"));
  assert.equal(metrics.is_synthetic, true);
  assert.ok(metrics.overall.xgboost_point.wape_pct < metrics.overall.naive_baseline.wape_pct);
  assert.ok(metrics.quantile_calibration.coverage_all_pct >= 70);
  assert.ok(metrics.split.test_rows > 100000);
});

test("gut vs ai backtest snapshot shows positive verified savings", () => {
  const bt = JSON.parse(readFileSync(new URL("../../data/gut_vs_ai_backtest.json", import.meta.url), "utf8"));
  assert.equal(bt.data_label, "SYNTHETIC");
  assert.ok(bt.overall.money_saved_inr > 0);
  assert.ok(bt.overall.money_saved_pct > 0);
  assert.ok(bt.festival_days.money_saved_inr > 0);
  assert.equal(bt.period.stores_count, 10);
});

test("key app routes exist for Next.js App Router", () => {
  for (const rel of [
    "../../app/page.tsx",
    "../../app/dashboard/page.tsx",
    "../../app/explain/page.tsx",
    "../../app/what-if/page.tsx",
    "../../app/gut-vs-ai/page.tsx",
    "../../app/copilot/page.tsx",
    "../../app/about/page.tsx",
    "../../app/stats/page.tsx",
    "../../app/not-found.tsx",
    "../../app/opengraph-image.tsx",
  ]) {
    const content = readFileSync(new URL(rel, import.meta.url), "utf8");
    assert.ok(content.length > 50, `Route ${rel} looks empty`);
  }
});
