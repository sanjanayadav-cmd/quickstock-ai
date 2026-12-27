"use client";

import { useEffect, useState } from "react";
import { CloudRain, PartyPopper, Sliders, Truck } from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { useApp } from "@/components/providers";
import { api, type CatalogResponse, type WhatIfResponse } from "@/lib/api";
import { formatINR } from "@/lib/utils";

export default function WhatIfPage() {
  const { selectedStore, setSelectedStore } = useApp();
  const [itemId, setItemId] = useState("SKU006");
  const [demandPct, setDemandPct] = useState(15);
  const [rainMm, setRainMm] = useState(0);
  const [delayHours, setDelayHours] = useState(0);
  const [festival, setFestival] = useState(false);
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [result, setResult] = useState<WhatIfResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.catalog().then(setCatalog).catch(() => {});
  }, []);

  useEffect(() => {
    const t = setTimeout(() => {
      setLoading(true);
      api
        .whatIf({
          store_id: selectedStore,
          item_id: itemId,
          demand_change_pct: demandPct,
          rain_mm: rainMm,
          supplier_delay_hours: delayHours,
          festival_toggle: festival,
        })
        .then(setResult)
        .catch(() => setResult(null))
        .finally(() => setLoading(false));
    }, 180);
    return () => clearTimeout(t);
  }, [selectedStore, itemId, demandPct, rainMm, delayHours, festival]);

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 space-y-6">
      <div>
        <Badge variant="cyan">
          <Sliders className="h-3 w-3" /> Interactive Scenario Lab · SYNTHETIC
        </Badge>
        <h1 className="mt-2 text-2xl sm:text-3xl font-bold tracking-tight">
          What-If Simulator
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Stress-test tomorrow&apos;s stock against demand spikes, monsoon rain, festivals, or late trucks.
        </p>
      </div>

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Controls Panel */}
        <Card className="lg:col-span-4 space-y-5">
          <div>
            <label className="text-[11px] font-medium text-muted-foreground">Store</label>
            <select
              value={selectedStore}
              onChange={(e) => setSelectedStore(e.target.value)}
              className="mt-1 h-10 w-full rounded-xl border border-border bg-muted/50 px-3 text-sm"
            >
              {(catalog?.stores || []).map((s) => (
                <option key={s.store_id} value={s.store_id} className="bg-slate-900">
                  {s.name} ({s.city})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="text-[11px] font-medium text-muted-foreground">Product SKU</label>
            <select
              value={itemId}
              onChange={(e) => setItemId(e.target.value)}
              className="mt-1 h-10 w-full rounded-xl border border-border bg-muted/50 px-3 text-sm"
            >
              {(catalog?.items || []).map((it) => (
                <option key={it.item_id} value={it.item_id} className="bg-slate-900">
                  {it.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium">
              <span>Demand Shock</span>
              <span className="num text-violet-400">{demandPct > 0 ? `+${demandPct}%` : `${demandPct}%`}</span>
            </div>
            <input
              type="range"
              min={-50}
              max={100}
              step={5}
              value={demandPct}
              onChange={(e) => setDemandPct(Number(e.target.value))}
              className="mt-2 w-full accent-violet-500"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium">
              <span className="flex items-center gap-1.5"><CloudRain className="h-3.5 w-3.5 text-cyan-400" /> Rainfall</span>
              <span className="num text-cyan-400">{rainMm} mm/hr</span>
            </div>
            <input
              type="range"
              min={0}
              max={30}
              step={1}
              value={rainMm}
              onChange={(e) => setRainMm(Number(e.target.value))}
              className="mt-2 w-full accent-cyan-500"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium">
              <span className="flex items-center gap-1.5"><Truck className="h-3.5 w-3.5 text-amber-400" /> Supplier Delay</span>
              <span className="num text-amber-400">+{delayHours}h</span>
            </div>
            <input
              type="range"
              min={0}
              max={48}
              step={6}
              value={delayHours}
              onChange={(e) => setDelayHours(Number(e.target.value))}
              className="mt-2 w-full accent-amber-500"
            />
          </div>

          <button
            type="button"
            onClick={() => setFestival((v) => !v)}
            className={`w-full flex items-center justify-between rounded-xl border px-4 py-3 text-sm font-medium transition-all ${
              festival
                ? "border-violet-500 bg-violet-500/20 text-violet-200 shadow-lg shadow-violet-600/20"
                : "border-border bg-muted/40 text-muted-foreground hover:text-foreground"
            }`}
          >
            <span className="flex items-center gap-2">
              <PartyPopper className="h-4 w-4 text-amber-400" /> Festival Day Toggle
            </span>
            <span className="font-mono text-xs">{festival ? "ON" : "OFF"}</span>
          </button>
        </Card>

        {/* Results Panel */}
        <div className="lg:col-span-8 space-y-5">
          {loading || !result ? (
            <Skeleton className="h-96 w-full" />
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <Card className="p-4">
                  <p className="text-[11px] text-muted-foreground">Baseline 24h</p>
                  <p className="num mt-1 text-2xl font-bold">{result.baseline.total_predicted}</p>
                </Card>
                <Card className="p-4 border-violet-500/30">
                  <p className="text-[11px] text-muted-foreground">Scenario 24h</p>
                  <p className="num mt-1 text-2xl font-bold text-violet-400">
                    {result.scenario.total_predicted_24h}
                  </p>
                </Card>
                <Card className="p-4">
                  <p className="text-[11px] text-muted-foreground">Demand Shift</p>
                  <p className={`num mt-1 text-2xl font-bold ${result.delta_pct >= 0 ? "text-cyan-400" : "text-rose-400"}`}>
                    {result.delta_pct >= 0 ? "+" : ""}
                    {result.delta_pct}%
                  </p>
                </Card>
                <Card className="p-4">
                  <p className="text-[11px] text-muted-foreground">Stockout Risk (₹)</p>
                  <p className="num mt-1 text-2xl font-bold text-amber-400">
                    {formatINR(result.scenario.stockout_risk_inr)}
                  </p>
                </Card>
              </div>

              <Card>
                <CardHeader>
                  <div>
                    <CardTitle>Baseline vs Scenario (Hourly)</CardTitle>
                    <CardDescription>{result.summary}</CardDescription>
                  </div>
                </CardHeader>
                <div className="h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart
                      data={result.hourly.map((h) => ({
                        hour: `${String(h.hour).padStart(2, "0")}:00`,
                        Baseline: h.baseline_predicted,
                        Scenario: h.scenario_predicted,
                      }))}
                    >
                      <defs>
                        <linearGradient id="scGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.35} />
                          <stop offset="95%" stopColor="#7c3aed" stopOpacity={0.04} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                      <XAxis dataKey="hour" stroke="#64748b" fontSize={11} />
                      <YAxis stroke="#64748b" fontSize={11} />
                      <Tooltip
                        contentStyle={{
                          background: "rgba(15,23,42,0.95)",
                          border: "1px solid rgba(148,163,184,0.25)",
                          borderRadius: "12px",
                          fontSize: "12px",
                        }}
                      />
                      <Legend />
                      <Area type="monotone" dataKey="Baseline" stroke="#94a3b8" strokeDasharray="4 4" fill="none" />
                      <Area type="monotone" dataKey="Scenario" stroke="#06b6d4" strokeWidth={2.5} fill="url(#scGrad)" />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-muted/40 px-4 py-3 text-xs">
                  <span>
                    Current stock: <strong className="num">{result.on_hand}</strong> {result.unit} ·
                    Recommended cover: <strong className="num text-cyan-400">{result.scenario.recommended_stock}</strong>
                  </span>
                  <Badge variant={result.extra_units_to_order > 0 ? "amber" : "emerald"}>
                    {result.extra_units_to_order > 0
                      ? `Order +${result.extra_units_to_order} extra ${result.unit}`
                      : "Existing buffer holds"}
                  </Badge>
                </div>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
