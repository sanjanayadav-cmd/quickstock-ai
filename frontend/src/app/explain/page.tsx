"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Brain, CloudRain, Sparkles, Tag } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { useApp } from "@/components/providers";
import { api, type CatalogResponse, type ExplainResponse } from "@/lib/api";

function ExplainContent() {
  const params = useSearchParams();
  const { selectedStore, setSelectedStore } = useApp();
  const [itemId, setItemId] = useState(params.get("item") || "SKU006");
  const [hourOffset, setHourOffset] = useState(12);
  const [rainMm, setRainMm] = useState(0);
  const [isPromo, setIsPromo] = useState(false);
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [data, setData] = useState<ExplainResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const s = params.get("store");
    if (s) setSelectedStore(s);
    api.catalog().then(setCatalog).catch(() => {});
  }, [params, setSelectedStore]);

  useEffect(() => {
    setLoading(true);
    api
      .explain(selectedStore, itemId, hourOffset, rainMm, isPromo)
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [selectedStore, itemId, hourOffset, rainMm, isPromo]);

  const chartData = (data?.contributions || []).map((c) => ({
    name: c.label.length > 22 ? c.label.slice(0, 22) + "…" : c.label,
    shap: c.shap_value,
    plain: c.plain_text,
  }));

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 space-y-6">
      <div>
        <Badge variant="default">
          <Brain className="h-3 w-3" /> SHAP Explainability · SYNTHETIC
        </Badge>
        <h1 className="mt-2 text-2xl sm:text-3xl font-bold tracking-tight">
          Why did QuickStock predict this?
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Exact TreeExplainer contributions translated into plain shopkeeper English.
        </p>
      </div>

      {/* Controls */}
      <Card className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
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
          <label className="text-[11px] font-medium text-muted-foreground flex justify-between">
            <span>Hours Ahead</span>
            <span className="num text-cyan-400">+{hourOffset}h</span>
          </label>
          <input
            type="range"
            min={1}
            max={48}
            value={hourOffset}
            onChange={(e) => setHourOffset(Number(e.target.value))}
            className="mt-3 w-full accent-violet-500"
          />
        </div>
        <div className="flex flex-col justify-between">
          <label className="text-[11px] font-medium text-muted-foreground flex justify-between">
            <span className="flex items-center gap-1"><CloudRain className="h-3 w-3" /> Rain (mm/hr)</span>
            <span className="num text-cyan-400">{rainMm} mm</span>
          </label>
          <div className="flex items-center gap-3 mt-1">
            <input
              type="range"
              min={0}
              max={25}
              value={rainMm}
              onChange={(e) => setRainMm(Number(e.target.value))}
              className="flex-1 accent-cyan-500"
            />
            <button
              type="button"
              onClick={() => setIsPromo((v) => !v)}
              className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                isPromo
                  ? "border-violet-500 bg-violet-500/20 text-violet-300"
                  : "border-border bg-muted/40 text-muted-foreground"
              }`}
            >
              <Tag className="h-3 w-3" /> Promo
            </button>
          </div>
        </div>
      </Card>

      {loading || !data ? (
        <div className="grid gap-5 lg:grid-cols-12">
          <Skeleton className="h-80 lg:col-span-7" />
          <Skeleton className="h-80 lg:col-span-5" />
        </div>
      ) : (
        <>
          {/* Headline Summary */}
          <Card className="border-violet-500/30 bg-violet-500/5">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="max-w-2xl">
                <p className="text-[11px] font-mono uppercase tracking-wider text-violet-400 flex items-center gap-1">
                  <Sparkles className="h-3.5 w-3.5" /> Plain-English Summary
                </p>
                <p className="mt-1.5 text-base sm:text-lg font-medium leading-snug">{data.summary}</p>
              </div>
              <div className="flex gap-3 shrink-0">
                <div className="rounded-xl bg-muted/50 px-4 py-2.5 text-center">
                  <p className="text-[10px] text-muted-foreground">Baseline</p>
                  <p className="num text-lg font-bold">{data.baseline_value.toFixed(1)}</p>
                </div>
                <div className="rounded-xl bg-brand-gradient px-4 py-2.5 text-center text-white">
                  <p className="text-[10px] text-white/80">Predicted</p>
                  <p className="num text-lg font-bold">{data.predicted_value.toFixed(1)}</p>
                </div>
              </div>
            </div>
          </Card>

          <div className="grid gap-5 lg:grid-cols-12">
            {/* SHAP Contribution Waterfall Bar */}
            <Card className="lg:col-span-7">
              <CardHeader>
                <div>
                  <CardTitle>SHAP Feature Impact (Units / Hour)</CardTitle>
                  <CardDescription>
                    Cyan bars push demand UP · Rose bars pull demand DOWN relative to baseline.
                  </CardDescription>
                </div>
              </CardHeader>
              <div className="h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} layout="vertical" margin={{ left: 10, right: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                    <XAxis type="number" stroke="#64748b" fontSize={11} />
                    <YAxis type="category" dataKey="name" width={140} stroke="#94a3b8" fontSize={11} />
                    <ReferenceLine x={0} stroke="#64748b" />
                    <Tooltip
                      contentStyle={{
                        background: "rgba(15,23,42,0.95)",
                        border: "1px solid rgba(148,163,184,0.25)",
                        borderRadius: "12px",
                        fontSize: "12px",
                      }}
                    />
                    <Bar dataKey="shap" radius={[0, 6, 6, 0]} name="SHAP impact (units)">
                      {chartData.map((entry, idx) => (
                        <Cell key={idx} fill={entry.shap >= 0 ? "#06b6d4" : "#f43f5e"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            {/* Plain-English Cards */}
            <Card className="lg:col-span-5">
              <CardHeader>
                <div>
                  <CardTitle>Shopkeeper Breakdown</CardTitle>
                  <CardDescription>Top reasons behind this exact hour&apos;s number.</CardDescription>
                </div>
              </CardHeader>
              <div className="space-y-2.5">
                {data.contributions.map((c) => (
                  <div
                    key={c.feature}
                    className="rounded-xl border border-border/60 bg-muted/30 p-3 text-xs leading-relaxed"
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="font-semibold text-foreground">{c.label}</span>
                      <Badge variant={c.shap_value >= 0 ? "cyan" : "rose"} className="font-mono">
                        {c.shap_value >= 0 ? "+" : ""}
                        {c.shap_value.toFixed(2)}
                      </Badge>
                    </div>
                    <p className="text-muted-foreground">{c.plain_text}</p>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}

export default function ExplainPage() {
  return (
    <Suspense fallback={<div className="mx-auto max-w-6xl p-8"><Skeleton className="h-96 w-full" /></div>}>
      <ExplainContent />
    </Suspense>
  );
}
