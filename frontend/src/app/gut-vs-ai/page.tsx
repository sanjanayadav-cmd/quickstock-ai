"use client";

import { useEffect, useState } from "react";
import { BarChart3, Dice5, ShieldCheck, Sparkles } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  REAL_BACKTEST,
  SPOILAGE_COST_REDUCTION_PCT,
  STOCKOUT_COST_REDUCTION_PCT,
} from "@/data/realMetrics";
import { useApp } from "@/components/providers";
import { api, type CatalogResponse, type MonteCarloResponse } from "@/lib/api";
import { formatINR, formatNumber } from "@/lib/utils";

export default function GutVsAiPage() {
  const { selectedStore } = useApp();
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [itemId, setItemId] = useState("SKU001");
  const [customStock, setCustomStock] = useState<number | undefined>(undefined);
  const [mc, setMc] = useState<MonteCarloResponse | null>(null);
  const [mcLoading, setMcLoading] = useState(true);

  useEffect(() => {
    api.catalog().then(setCatalog).catch(() => {});
  }, []);

  useEffect(() => {
    setMcLoading(true);
    api
      .monteCarlo({ store_id: selectedStore, item_id: itemId, n_sims: 1000, stock_level: customStock })
      .then((res) => {
        setMc(res);
      })
      .catch(() => setMc(null))
      .finally(() => setMcLoading(false));
  }, [selectedStore, itemId, customStock]);

  const g = REAL_BACKTEST.overall.gut;
  const a = REAL_BACKTEST.overall.ai;

  const costCompareData = [
    { name: "Spoilage Cost", Gut: Math.round(g.spoilage_cost_inr), AI: Math.round(a.spoilage_cost_inr) },
    { name: "Stockout Cost", Gut: Math.round(g.stockout_cost_inr), AI: Math.round(a.stockout_cost_inr) },
    { name: "Total Loss", Gut: Math.round(g.total_error_cost_inr), AI: Math.round(a.total_error_cost_inr) },
  ];

  const categorySavings = REAL_BACKTEST.by_category.slice(0, 8).map((c) => ({
    name: c.category.replace("_", " "),
    saved: Math.round(c.money_saved_inr),
  }));

  const stockoutProb = mc?.current_evaluation.stockout_probability_pct ?? 0;
  const riskColor =
    stockoutProb >= 45 ? "text-rose-400" : stockoutProb >= 20 ? "text-amber-400" : "text-emerald-400";

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 space-y-8">
      {/* Header */}
      <div>
        <Badge variant="emerald">
          <BarChart3 className="h-3 w-3" /> Real Held-Out Backtest · SYNTHETIC
        </Badge>
        <h1 className="mt-2 text-2xl sm:text-3xl font-bold tracking-tight">
          Gut vs AI &amp; Monte Carlo Risk Meter
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Evaluated across {formatNumber(REAL_BACKTEST.period.store_item_days)} unseen store-item-days (
          {REAL_BACKTEST.period.start_date} → {REAL_BACKTEST.period.end_date}, incl. Diwali 2026).
        </p>
      </div>

      {/* Headline Backtest Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="border-emerald-500/30 bg-emerald-500/5 p-4">
          <p className="text-xs text-muted-foreground">Total Saved (59 days)</p>
          <p className="num mt-1 text-2xl font-extrabold text-emerald-400">
            {formatINR(REAL_BACKTEST.overall.money_saved_inr, true)}
          </p>
          <p className="text-[11px] font-mono text-emerald-300 mt-1">
            {REAL_BACKTEST.overall.money_saved_pct}% lower total loss
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-muted-foreground">Spoilage Cost Reduction</p>
          <p className="num mt-1 text-2xl font-extrabold text-cyan-400">
            -{SPOILAGE_COST_REDUCTION_PCT}%
          </p>
          <p className="text-[11px] text-muted-foreground mt-1">
            {formatINR(g.spoilage_cost_inr, true)} → {formatINR(a.spoilage_cost_inr, true)}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-muted-foreground">Stockout Cost Reduction</p>
          <p className="num mt-1 text-2xl font-extrabold text-violet-400">
            -{STOCKOUT_COST_REDUCTION_PCT}%
          </p>
          <p className="text-[11px] text-muted-foreground mt-1">
            {formatINR(g.stockout_cost_inr, true)} → {formatINR(a.stockout_cost_inr, true)}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-muted-foreground">Stockout Event Rate</p>
          <p className="num mt-1 text-2xl font-extrabold text-foreground">
            {a.stockout_event_rate_pct}%
          </p>
          <p className="text-[11px] text-muted-foreground mt-1">
            Down from {g.stockout_event_rate_pct}% under Gut Rule
          </p>
        </Card>
      </div>

      {/* Charts */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Spoilage &amp; Stockout Loss (INR)</CardTitle>
              <CardDescription>Gut Rule (+30% flat on festivals) vs QuickStock AI Newsvendor.</CardDescription>
            </div>
          </CardHeader>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={costCompareData}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={11} tickFormatter={(v) => `₹${(v / 100000).toFixed(0)}L`} />
                <Tooltip
                  formatter={(v: number) => formatINR(v)}
                  contentStyle={{ background: "rgba(15,23,42,0.95)", borderRadius: "12px", fontSize: "12px" }}
                />
                <Legend />
                <Bar dataKey="Gut" fill="#f43f5e" radius={[6, 6, 0, 0]} />
                <Bar dataKey="AI" fill="#06b6d4" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Top Category Savings (INR)</CardTitle>
              <CardDescription>
                Waste % went {g.waste_pct}% → {a.waste_pct}% because AI cheaply buffers chips while leaning expensive milk.
              </CardDescription>
            </div>
          </CardHeader>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={categorySavings} layout="vertical" margin={{ left: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis type="number" stroke="#64748b" fontSize={11} tickFormatter={(v) => `₹${(v / 100000).toFixed(1)}L`} />
                <YAxis type="category" dataKey="name" width={100} stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  formatter={(v: number) => formatINR(v)}
                  contentStyle={{ background: "rgba(15,23,42,0.95)", borderRadius: "12px", fontSize: "12px" }}
                />
                <Bar dataKey="saved" fill="#7c3aed" radius={[0, 6, 6, 0]} name="INR Saved" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Monte Carlo 1,000x Simulator */}
      <Card className="border-violet-500/30 space-y-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <Badge variant="default">
              <Dice5 className="h-3 w-3" /> Simulate Tomorrow 1,000 Times
            </Badge>
            <h2 className="mt-2 text-xl font-bold tracking-tight">Monte Carlo Stockout Risk Meter</h2>
            <p className="text-xs text-muted-foreground">
              Samples 1,000 demand realizations calibrated to XGBoost&apos;s [P10, P50, P90] quantiles.
            </p>
          </div>
          <select
            aria-label="Select item for Monte Carlo"
            value={itemId}
            onChange={(e) => {
              setItemId(e.target.value);
              setCustomStock(undefined);
            }}
            className="h-10 rounded-xl border border-border bg-muted/50 px-3 text-sm"
          >
            {(catalog?.items || []).map((it) => (
              <option key={it.item_id} value={it.item_id} className="bg-slate-900">
                {it.name}
              </option>
            ))}
          </select>
        </div>

        {mcLoading || !mc ? (
          <Skeleton className="h-72 w-full" />
        ) : (
          <>
            <div className="grid gap-4 md:grid-cols-12 items-center">
              <div className="md:col-span-5 space-y-3 rounded-2xl bg-muted/30 border border-border/70 p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-muted-foreground">Stockout Probability</span>
                  <span className={`num text-3xl font-extrabold ${riskColor}`}>
                    {stockoutProb.toFixed(1)}%
                  </span>
                </div>
                <div className="h-3 w-full overflow-hidden rounded-full bg-muted">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      stockoutProb >= 45
                        ? "bg-rose-500"
                        : stockoutProb >= 20
                          ? "bg-amber-400"
                          : "bg-emerald-400"
                    }`}
                    style={{ width: `${Math.min(100, Math.max(2, stockoutProb))}%` }}
                  />
                </div>
                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span>Test Stock Level</span>
                    <span className="num font-semibold text-cyan-400">
                      {customStock ?? mc.on_hand} {mc.unit}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={Math.max(0, Math.round(mc.forecast_p10 * 0.5))}
                    max={Math.max(20, Math.round(mc.forecast_p90 * 1.35))}
                    value={customStock ?? mc.on_hand}
                    onChange={(e) => setCustomStock(Number(e.target.value))}
                    className="w-full accent-violet-500"
                  />
                </div>
                <div className="flex items-center justify-between text-xs pt-1 border-t border-border/50">
                  <span className="flex items-center gap-1 text-emerald-400">
                    <ShieldCheck className="h-3.5 w-3.5" /> Profit-Optimal Stock
                  </span>
                  <span className="num font-bold">
                    {mc.optimal_stock.stock_level} {mc.unit} ({mc.optimal_stock.stockout_probability_pct}% risk)
                  </span>
                </div>
                <p className="text-[11px] text-muted-foreground flex items-center gap-1">
                  <Sparkles className="h-3 w-3 text-violet-400" />
                  Expected profit: <span className="num text-foreground">{formatINR(mc.current_evaluation.expected_profit_inr)}</span> ·
                  Expected waste: <span className="num text-foreground">{mc.current_evaluation.expected_waste_units}</span> {mc.unit}
                </p>
              </div>

              <div className="md:col-span-7 h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={mc.histogram}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                    <XAxis dataKey="label" stroke="#64748b" fontSize={10} interval={1} />
                    <YAxis stroke="#64748b" fontSize={11} />
                    <Tooltip
                      contentStyle={{ background: "rgba(15,23,42,0.95)", borderRadius: "12px", fontSize: "12px" }}
                    />
                    <Bar dataKey="count" radius={[6, 6, 0, 0]} name="Simulated days">
                      {mc.histogram.map((b, i) => (
                        <Cell
                          key={i}
                          fill={b.bin_start > (customStock ?? mc.on_hand) ? "#f43f5e" : "#06b6d4"}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={mc.stock_curve}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                  <XAxis dataKey="stock_level" stroke="#94a3b8" fontSize={11} label={{ value: "Stock Level", position: "insideBottom", offset: -4, fill: "#64748b", fontSize: 10 }} />
                  <YAxis stroke="#64748b" fontSize={11} tickFormatter={(v) => `${v}%`} />
                  <Tooltip
                    contentStyle={{ background: "rgba(15,23,42,0.95)", borderRadius: "12px", fontSize: "12px" }}
                  />
                  <Line type="monotone" dataKey="stockout_probability_pct" stroke="#f43f5e" strokeWidth={2.5} name="Stockout Probability (%)" />
                  <Line type="monotone" dataKey="service_level_pct" stroke="#10b981" strokeWidth={2} strokeDasharray="4 4" name="Service Level (%)" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
