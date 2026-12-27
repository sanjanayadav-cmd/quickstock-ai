"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  Brain,
  Clock,
  Download,
  MapPin,
  Package,
  RefreshCw,
  ShoppingBag,
  Sparkles,
  Upload,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { toast } from "sonner";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { StoreHeatmap } from "@/components/store-heatmap";
import { useApp } from "@/components/providers";
import {
  api,
  type AlertsResponse,
  type CatalogResponse,
  type ForecastResponse,
  type InventoryResponse,
  type OrderEvent,
  type RestockPlanResponse,
} from "@/lib/api";
import { formatINR } from "@/lib/utils";

export default function DashboardPage() {
  const { selectedStore, setSelectedStore } = useApp();
  const [selectedItem, setSelectedItem] = useState("SKU001");
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [inventory, setInventory] = useState<InventoryResponse | null>(null);
  const [alerts, setAlerts] = useState<AlertsResponse | null>(null);
  const [restock, setRestock] = useState<RestockPlanResponse | null>(null);
  const [orders, setOrders] = useState<OrderEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [simulating, setSimulating] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [csvResult, setCsvResult] = useState<Record<string, unknown> | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);

  useEffect(() => {
    api
      .catalog()
      .then((c) => setCatalog(c))
      .catch(() => setApiError("Could not reach the FastAPI backend. Start uvicorn on port 8000 for live data."));
  }, []);

  const loadStoreData = useCallback(async (storeId: string, itemId: string) => {
    setLoading(true);
    setApiError(null);
    try {
      const [fc, inv, al, rp, ord] = await Promise.all([
        api.forecast(storeId, itemId, 24),
        api.inventory(storeId),
        api.alerts(storeId, 10),
        api.restockPlan(storeId, 12),
        api.recentOrders(storeId, 8),
      ]);
      setForecast(fc);
      setInventory(inv);
      setAlerts(al);
      setRestock(rp);
      setOrders(ord.orders);
    } catch (e) {
      setApiError(e instanceof Error ? e.message : "Failed to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadStoreData(selectedStore, selectedItem);
  }, [selectedStore, selectedItem, loadStoreData]);

  const triggerSimulatedOrders = async () => {
    setSimulating(true);
    try {
      const res = await api.simulateOrders(selectedStore, 4);
      setOrders((prev) => [...res.orders, ...prev].slice(0, 10));
      toast.success(`+${res.created_count} live simulated orders arrived`);
      const inv = await api.inventory(selectedStore);
      setInventory(inv);
    } catch {
      toast.error("Failed to simulate orders — check backend connection.");
    } finally {
      setSimulating(false);
    }
  };

  const handleCsvUpload = async (file: File | undefined) => {
    if (!file) return;
    setUploading(true);
    try {
      const res = await api.uploadForecast(file, 7);
      setCsvResult(res);
      toast.success("CSV auto-mapped & forecasted!", {
        description: `${String(res.rows_parsed)} rows parsed across ${String(res.items_forecasted)} item(s).`,
      });
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "CSV upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const exportRestockCsv = () => {
    if (!restock) return;
    const header = "item_id,item_name,category,on_hand,forecast_p10,forecast_mid,forecast_p90,critical_ratio,order_qty,order_cost_inr,priority\n";
    const rows = restock.items
      .map(
        (r) =>
          `${r.item_id},"${r.item_name}",${r.category},${r.on_hand},${r.forecast_p10},${r.forecast_mid},${r.forecast_p90},${r.critical_ratio},${r.order_qty},${r.order_cost_inr},${r.priority}`
      )
      .join("\n");
    const blob = new Blob([header + rows], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `quickstock-restock-${selectedStore}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success("Restock plan exported as CSV");
  };

  const activeStore = catalog?.stores.find((s) => s.store_id === selectedStore);
  const criticalItems = inventory?.items.filter((i) => i.status === "critical").slice(0, 4) || [];

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 space-y-6">
      {/* Header + Store Switcher */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="amber">SYNTHETIC LIVE DEMO</Badge>
            {activeStore && (
              <Badge variant="cyan">
                {activeStore.store_type === "dark_store" ? "24/7 Dark Store" : "Kirana"} · {activeStore.city}
              </Badge>
            )}
          </div>
          <h1 className="mt-2 text-2xl sm:text-3xl font-bold tracking-tight">
            {activeStore?.name || "Store Dashboard"}
          </h1>
          <p className="text-xs text-muted-foreground">
            Real-time P10–P90 forecasts, stockout countdowns, and cost-aware restock priorities.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Select store"
            value={selectedStore}
            onChange={(e) => setSelectedStore(e.target.value)}
            className="glass h-10 rounded-xl px-3 text-sm outline-none focus:ring-2 focus:ring-violet-500/60"
          >
            {(catalog?.stores || [{ store_id: "STR01", name: "Sri Lakshmi Kirana", city: "Bengaluru" }]).map((s) => (
              <option key={s.store_id} value={s.store_id} className="bg-slate-900 text-white">
                {s.store_id} · {s.name} ({s.city})
              </option>
            ))}
          </select>

          <Button variant="secondary" size="sm" onClick={triggerSimulatedOrders} disabled={simulating}>
            <Activity className={`h-3.5 w-3.5 text-emerald-400 ${simulating ? "animate-pulse" : ""}`} />
            {simulating ? "Simulating..." : "Simulate Orders"}
          </Button>
          <Button variant="ghost" size="icon" onClick={() => loadStoreData(selectedStore, selectedItem)} aria-label="Refresh dashboard">
            <RefreshCw className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {apiError && (
        <div className="glass rounded-2xl border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-amber-200 flex items-center gap-3">
          <AlertTriangle className="h-5 w-5 shrink-0 text-amber-400" />
          <div>
            <p className="font-semibold">Backend Connection Needed</p>
            <p className="text-xs text-amber-200/80">{apiError}</p>
          </div>
        </div>
      )}

      {/* KPI Strip */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Card className="p-4">
          <p className="text-xs text-muted-foreground">Critical Stockouts</p>
          {loading ? (
            <Skeleton className="mt-2 h-8 w-16" />
          ) : (
            <p className="num mt-1 text-2xl sm:text-3xl font-bold text-rose-400">
              {inventory?.critical_count ?? "—"}
            </p>
          )}
          <p className="text-[11px] text-muted-foreground mt-1">&lt; 12h cover remaining</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-muted-foreground">Low Stock Items</p>
          {loading ? (
            <Skeleton className="mt-2 h-8 w-16" />
          ) : (
            <p className="num mt-1 text-2xl sm:text-3xl font-bold text-amber-400">
              {inventory?.low_count ?? "—"}
            </p>
          )}
          <p className="text-[11px] text-muted-foreground mt-1">Reorder tomorrow</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-muted-foreground">Healthy SKUs</p>
          {loading ? (
            <Skeleton className="mt-2 h-8 w-16" />
          ) : (
            <p className="num mt-1 text-2xl sm:text-3xl font-bold text-emerald-400">
              {inventory?.healthy_count ?? "—"}
            </p>
          )}
          <p className="text-[11px] text-muted-foreground mt-1">Out of {inventory?.total_skus ?? 60} tracked</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-muted-foreground">Risk Addressed (Plan)</p>
          {loading ? (
            <Skeleton className="mt-2 h-8 w-24" />
          ) : (
            <p className="num mt-1 text-2xl sm:text-3xl font-bold text-cyan-400">
              {restock ? formatINR(restock.total_risk_addressed_inr, true) : "—"}
            </p>
          )}
          <p className="text-[11px] text-muted-foreground mt-1">Top 12 prioritized SKUs</p>
        </Card>
      </div>

      {/* Main Forecast Chart + Live Order Feed */}
      <div className="grid gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader className="flex-col sm:flex-row sm:items-center">
            <div>
              <CardTitle>24-Hour Forecast with P10–P90 Confidence Band</CardTitle>
              <CardDescription>
                {forecast
                  ? `${forecast.item_name} · Mid: ${forecast.total_p50} | Range: [${forecast.total_p10} – ${forecast.total_p90}] | Smart Rec: ${forecast.recommended_stock} ${forecast.unit}`
                  : "Loading XGBoost quantile bands..."}
              </CardDescription>
            </div>
            <div className="flex items-center gap-2">
              <select
                aria-label="Select item"
                value={selectedItem}
                onChange={(e) => setSelectedItem(e.target.value)}
                className="h-9 rounded-lg border border-border bg-muted/60 px-2.5 text-xs outline-none"
              >
                {(catalog?.items || []).map((it) => (
                  <option key={it.item_id} value={it.item_id} className="bg-slate-900 text-white">
                    {it.name}
                  </option>
                ))}
              </select>
              <Link href={`/explain?store=${selectedStore}&item=${selectedItem}`}>
                <Button variant="outline" size="sm">
                  <Brain className="h-3.5 w-3.5 text-violet-400" /> Why?
                </Button>
              </Link>
            </div>
          </CardHeader>

          {loading || !forecast ? (
            <Skeleton className="h-72 w-full" />
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={forecast.points.map((p) => ({
                    hour: `${String(p.hour).padStart(2, "0")}:00`,
                    p10: p.p10,
                    p50: p.p50,
                    p90: p.p90,
                    predicted: p.predicted,
                  }))}
                >
                  <defs>
                    <linearGradient id="dashBand" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#7c3aed" stopOpacity={0.38} />
                      <stop offset="95%" stopColor="#06b6d4" stopOpacity={0.04} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                  <XAxis dataKey="hour" stroke="#64748b" fontSize={11} tickLine={false} />
                  <YAxis stroke="#64748b" fontSize={11} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      background: "rgba(15,23,42,0.94)",
                      border: "1px solid rgba(148,163,184,0.25)",
                      borderRadius: "12px",
                      fontSize: "12px",
                    }}
                  />
                  <Area type="monotone" dataKey="p90" stroke="#06b6d4" strokeWidth={1.5} fill="url(#dashBand)" name="P90 (High)" />
                  <Area type="monotone" dataKey="predicted" stroke="#a78bfa" strokeWidth={2.5} fill="none" name="XGBoost Point" />
                  <Area type="monotone" dataKey="p10" stroke="#64748b" strokeDasharray="4 4" fill="none" name="P10 (Low)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        {/* Live Order Feed */}
        <Card className="lg:col-span-4 flex flex-col">
          <CardHeader>
            <div>
              <CardTitle className="flex items-center gap-2">
                <ShoppingBag className="h-4 w-4 text-emerald-400" /> Live Order Feed
              </CardTitle>
              <CardDescription>Click &ldquo;Simulate Orders&rdquo; to push fresh orders.</CardDescription>
            </div>
          </CardHeader>
          <div className="flex-1 space-y-2 overflow-y-auto max-h-72 pr-1">
            {orders.length === 0 ? (
              <div className="rounded-xl border border-dashed border-border p-6 text-center text-xs text-muted-foreground">
                No recent orders yet. Click <strong>Simulate Orders</strong> above to make the feed live!
              </div>
            ) : (
              orders.map((o, idx) => (
                <div
                  key={`${o.id ?? "sim"}-${idx}`}
                  className="flex items-center justify-between rounded-xl border border-border/60 bg-muted/30 px-3 py-2.5 text-xs"
                >
                  <div className="min-w-0">
                    <p className="font-medium truncate">{o.item_name}</p>
                    <p className="text-[10px] text-muted-foreground uppercase tracking-wide">
                      {o.channel.replace("_", " ")} · Qty {o.quantity}
                    </p>
                  </div>
                  <span className="num font-semibold text-emerald-400 ml-2">
                    {formatINR(o.revenue_inr)}
                  </span>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>

      {/* Stockout Countdown Cards */}
      {criticalItems.length > 0 && (
        <div>
          <h2 className="mb-3 text-sm font-semibold flex items-center gap-2">
            <Clock className="h-4 w-4 text-rose-400" /> Stock-Out Countdown Cards
          </h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {criticalItems.map((it) => {
              const hoursLeft = Math.max(1, Math.round(it.days_of_cover * 24));
              return (
                <Card key={it.item_id} className="border-rose-500/30 bg-rose-500/5 p-4">
                  <div className="flex items-start justify-between gap-2">
                    <Badge variant="rose">~{hoursLeft}h left</Badge>
                    <span className="num text-xs text-muted-foreground">{it.on_hand} on hand</span>
                  </div>
                  <p className="mt-2.5 text-sm font-semibold truncate">{it.item_name}</p>
                  <p className="mt-1 text-[11px] text-muted-foreground">
                    24h forecast: <span className="num text-foreground">{it.forecast_next_24h}</span>{" "}
                    {it.unit} · Suggest: <span className="num text-cyan-400">+{it.suggested_order_qty}</span>
                  </p>
                </Card>
              );
            })}
          </div>
        </div>
      )}

      {/* Demand Heatmap Map + Alerts */}
      <div className="grid gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader>
            <div>
              <CardTitle className="flex items-center gap-2">
                <MapPin className="h-4 w-4 text-cyan-400" /> India Demand Heatmap (10 Stores)
              </CardTitle>
              <CardDescription>
                Purple = 24/7 Dark Store · Amber = Kirana · Cyan = Active Store. Click any marker to switch.
              </CardDescription>
            </div>
          </CardHeader>
          {catalog ? (
            <StoreHeatmap
              stores={catalog.stores}
              selectedStore={selectedStore}
              onSelectStore={(id) => {
                setSelectedStore(id);
                toast.success(`Switched to ${id}`);
              }}
            />
          ) : (
            <Skeleton className="h-[280px] w-full" />
          )}
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <div>
              <CardTitle className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-400" /> Priority Alerts
              </CardTitle>
              <CardDescription>{alerts?.high_severity ?? 0} high-severity items flagged</CardDescription>
            </div>
          </CardHeader>
          <div className="space-y-2.5 max-h-[280px] overflow-y-auto pr-1">
            {(alerts?.alerts || []).map((a) => (
              <div key={a.alert_id} className="rounded-xl border border-border/70 bg-muted/30 p-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <Badge variant={a.severity === "high" ? "rose" : a.severity === "medium" ? "amber" : "cyan"}>
                    {a.alert_type.replace("_", " ")}
                  </Badge>
                  <span className="font-mono text-[10px] text-muted-foreground">{a.item_id}</span>
                </div>
                <p className="mt-1.5 font-medium text-foreground">{a.message}</p>
                <p className="mt-0.5 text-[11px] text-cyan-400">{a.recommended_action}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Cost-Aware Restock Plan + CSV Upload */}
      <div className="grid gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-8 overflow-hidden">
          <CardHeader className="flex-col sm:flex-row sm:items-center">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Package className="h-4 w-4 text-violet-400" /> Cost-Aware Restock Plan
              </CardTitle>
              <CardDescription>
                Ranked by INR risk using Newsvendor CR = Cu/(Cu+Co). Milk stays lean; chips buffer up.
              </CardDescription>
            </div>
            <Button variant="secondary" size="sm" onClick={exportRestockCsv} disabled={!restock}>
              <Download className="h-3.5 w-3.5" /> Export CSV
            </Button>
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border/70 text-left text-muted-foreground">
                  <th className="pb-2 pr-3 font-medium">Item</th>
                  <th className="pb-2 px-2 font-medium text-right">Stock</th>
                  <th className="pb-2 px-2 font-medium text-right">P10–P90</th>
                  <th className="pb-2 px-2 font-medium text-right">CR</th>
                  <th className="pb-2 px-2 font-medium text-right">Order</th>
                  <th className="pb-2 pl-2 font-medium text-right">Risk (₹)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40">
                {(restock?.items || []).map((r) => (
                  <tr key={r.item_id} className="hover:bg-muted/30">
                    <td className="py-2.5 pr-3">
                      <p className="font-medium text-foreground">{r.item_name}</p>
                      <p className="text-[10px] text-muted-foreground">{r.category.replace("_", " ")} · {r.perishability_days}d shelf</p>
                    </td>
                    <td className="py-2.5 px-2 text-right num">{r.on_hand}</td>
                    <td className="py-2.5 px-2 text-right num text-muted-foreground">
                      {Math.round(r.forecast_p10)}–{Math.round(r.forecast_p90)}
                    </td>
                    <td className="py-2.5 px-2 text-right num">{r.critical_ratio.toFixed(2)}</td>
                    <td className="py-2.5 px-2 text-right num font-semibold text-cyan-400">
                      {r.order_qty > 0 ? `+${r.order_qty}` : "Skip"}
                    </td>
                    <td className="py-2.5 pl-2 text-right num font-semibold">
                      {formatINR(r.total_risk_inr)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="lg:col-span-4">
          <CardHeader>
            <div>
              <CardTitle className="flex items-center gap-2">
                <Upload className="h-4 w-4 text-cyan-400" /> Forecast Your Own CSV
              </CardTitle>
              <CardDescription>
                Auto-maps headers like <code>date</code>, <code>product</code>, <code>qty</code> and generates a 7-day range forecast.
              </CardDescription>
            </div>
          </CardHeader>
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-border/80 bg-muted/20 p-6 text-center transition-colors hover:border-violet-500/50 hover:bg-violet-500/5">
            <Sparkles className="h-7 w-7 text-violet-400" />
            <span className="mt-2 text-sm font-medium">
              {uploading ? "Forecasting..." : "Choose a .csv file"}
            </span>
            <span className="mt-1 text-[11px] text-muted-foreground">Max 5 MB · Runs locally in seconds</span>
            <input
              type="file"
              accept=".csv"
              className="hidden"
              onChange={(e) => handleCsvUpload(e.target.files?.[0])}
            />
          </label>
          {csvResult && (
            <div className="mt-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 p-3 text-xs space-y-1">
              <p className="font-semibold text-emerald-300">Auto-mapping detected:</p>
              <p className="font-mono text-[11px] text-muted-foreground">
                {JSON.stringify(csvResult.auto_mapping)}
              </p>
              <p className="text-foreground">
                Forecasted <strong>{String(csvResult.items_forecasted)}</strong> item(s) across{" "}
                <strong>{String(csvResult.horizon_days)}</strong> days.
              </p>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
