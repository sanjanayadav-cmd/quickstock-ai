import { AlertCircle, Brain, Database, Github, Layers, Sparkles } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { REAL_METRICS, REPO_URL } from "@/data/realMetrics";
import { formatNumber } from "@/lib/utils";

export default function AboutPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6 space-y-6">
      <div>
        <Badge variant="amber">Transparency · SYNTHETIC DATA</Badge>
        <h1 className="mt-2 text-3xl sm:text-4xl font-bold tracking-tight">
          About QuickStock AI
        </h1>
        <p className="mt-2 text-base text-muted-foreground leading-relaxed">
          Big retail chains employ entire forecasting teams. India&apos;s neighborhood kirana stores
          and dark stores rely on gut feeling — causing empty shelves on peak evenings and spoiled
          milk after overestimated festivals. QuickStock AI closes that gap.
        </p>
      </div>

      <Card className="space-y-3">
        <h2 className="text-lg font-semibold flex items-center gap-2">
          <Brain className="h-5 w-5 text-violet-400" /> How the Model Works (in plain words)
        </h2>
        <ol className="space-y-2.5 text-sm text-muted-foreground list-decimal list-inside leading-relaxed">
          <li>
            <strong className="text-foreground">Learns patterns from past sales:</strong> Uses hour
            of day, weekday/weekend, salary week (1st–5th &amp; month-end), rain, temperature,
            promotions, and curated Indian festival windows.
          </li>
          <li>
            <strong className="text-foreground">Strict no-cheating time split:</strong> Trained only
            on past months and tested on an unseen future{" "}
            <span className="num text-foreground">{REAL_METRICS.split.test_days}-day</span> window (
            {formatNumber(REAL_METRICS.split.test_rows)} hourly rows including Diwali 2026).
          </li>
          <li>
            <strong className="text-foreground">Predicts a range, not one number:</strong> Three
            quantile XGBoost models output P10 (low), P50 (typical), and P90 (busy day). Hourly
            spreads are variance-pooled so daily bands stay honest instead of exploding by √24.
          </li>
          <li>
            <strong className="text-foreground">Balances spoilage vs stockouts:</strong> Uses the
            Newsvendor critical ratio <code className="font-mono text-cyan-400">CR = Cu / (Cu + Co)</code>{" "}
            so milk (2-day shelf life) stays lean while chips (120-day shelf life) carry smart buffer.
          </li>
          <li>
            <strong className="text-foreground">Explains every prediction:</strong>{" "}
            <code className="font-mono">shap.TreeExplainer</code> calculates the exact push/pull of
            each factor and converts it into plain English.
          </li>
        </ol>
      </Card>

      <Card className="space-y-3 border-amber-500/30 bg-amber-500/5">
        <h2 className="text-lg font-semibold flex items-center gap-2">
          <Database className="h-5 w-5 text-amber-400" /> How the Synthetic Data Generator Works
        </h2>
        <p className="text-sm text-muted-foreground leading-relaxed">
          No private retailer data is used. Our deterministic NumPy generator (<code>seed=42</code>)
          simulates <strong className="text-foreground">10 Indian stores</strong> (6 kiranas + 4
          dark stores across 6 cities) × <strong className="text-foreground">60 SKUs</strong> across
          12 categories × hourly sales for 18 months (
          <span className="num text-foreground">{formatNumber(REAL_METRICS.dataset.total_rows)}</span>{" "}
          rows). Category-specific festival multipliers lift sweets (+85% on Diwali) and puja (+120%)
          while dipping instant food (−22%) and fresh produce (−18%), combined with Gamma-Poisson
          count noise.
        </p>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-lg font-semibold flex items-center gap-2">
          <AlertCircle className="h-5 w-5 text-rose-400" /> Honest Limitations
        </h2>
        <ul className="space-y-2 text-sm text-muted-foreground list-disc list-inside leading-relaxed">
          <li>Metrics reflect synthetic patterns — real-world POS data includes messier missing values, stockout censoring, and local competitor shocks.</li>
          <li>Hourly WAPE ({REAL_METRICS.overall.xgboost_point.wape_pct}%) appears higher than daily WAPE because predicting exact single-hour Poisson counts of 1–4 units has irreducible random variance.</li>
          <li>Open-Meteo weather forecasts can be wrong, so production deployments should refresh forecasts intraday and retain human manager overrides.</li>
          <li>Free-tier backend hosting sleeps after idle periods (first load may show our &ldquo;Waking up the server...&rdquo; screen).</li>
        </ul>
      </Card>

      <Card className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-gradient text-white">
            <Layers className="h-5 w-5" />
          </div>
          <div>
            <p className="font-semibold flex items-center gap-1.5">
              Open Source &amp; Reproducible <Sparkles className="h-3.5 w-3.5 text-cyan-400" />
            </p>
            <p className="text-xs text-muted-foreground">
              Every metric in this app is generated directly by code in <code>docs/METRICS.md</code>.
            </p>
          </div>
        </div>
        <a href={REPO_URL} target="_blank" rel="noreferrer">
          <Button variant="secondary">
            <Github className="h-4 w-4" /> View Source on GitHub
          </Button>
        </a>
      </Card>
    </div>
  );
}
