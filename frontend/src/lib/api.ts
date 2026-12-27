"use client";

export interface StoreSpec {
  store_id: string;
  name: string;
  city: string;
  area: string;
  region: string;
  store_type: "kirana" | "dark_store";
  lat: number;
  lon: number;
  demand_scale: number;
  open_hour: number;
  close_hour: number;
}

export interface ItemSpec {
  item_id: string;
  name: string;
  category: string;
  unit: string;
  price_inr: number;
  cost_inr: number;
  perishability_days: number;
  perishability_score: number;
  stockout_cost_inr: number;
}

export interface CatalogResponse {
  data_label: string;
  categories: string[];
  stores: StoreSpec[];
  items: ItemSpec[];
}

export interface ForecastPoint {
  timestamp: string;
  hour: number;
  predicted: number;
  p10: number;
  p50: number;
  p90: number;
  is_festival: boolean;
  festival_name: string | null;
  rain_mm: number;
  temperature_c: number;
  is_promo: boolean;
}

export interface ForecastResponse {
  store_id: string;
  store_name: string;
  city: string;
  item_id: string;
  item_name: string;
  category: string;
  unit: string;
  horizon_hours: number;
  total_predicted: number;
  total_p10: number;
  total_p50: number;
  total_p90: number;
  recommended_stock: number;
  data_label: string;
  points: ForecastPoint[];
}

export interface ExplainContribution {
  feature: string;
  label: string;
  value: number;
  shap_value: number;
  direction: "up" | "down" | "neutral";
  plain_text: string;
}

export interface ExplainResponse {
  store_id: string;
  store_name: string;
  item_id: string;
  item_name: string;
  category: string;
  timestamp: string;
  baseline_value: number;
  predicted_value: number;
  p10: number;
  p50: number;
  p90: number;
  summary: string;
  reasons: string[];
  contributions: ExplainContribution[];
  data_label: string;
}

export interface InventoryItem {
  store_id: string;
  store_name: string;
  city: string;
  item_id: string;
  item_name: string;
  category: string;
  unit: string;
  price_inr: number;
  cost_inr: number;
  perishability_days: number;
  on_hand: number;
  reorder_point: number;
  par_level: number;
  avg_daily_units: number;
  forecast_next_24h: number;
  forecast_p10_24h: number;
  forecast_p90_24h: number;
  days_of_cover: number;
  status: "critical" | "low" | "healthy" | "overstock";
  suggested_order_qty: number;
}

export interface InventoryResponse {
  store_id: string;
  total_skus: number;
  critical_count: number;
  low_count: number;
  healthy_count: number;
  overstock_count: number;
  items: InventoryItem[];
  data_label: string;
}

export interface AlertItem {
  alert_id: string;
  store_id: string;
  store_name: string;
  item_id: string;
  item_name: string;
  category: string;
  alert_type: "stockout_risk" | "overstock" | "festival_surge";
  severity: "high" | "medium" | "low";
  on_hand: number;
  forecast_next_24h: number;
  hours_until_stockout: number | null;
  message: string;
  recommended_action: string;
}

export interface AlertsResponse {
  store_id: string | null;
  total_alerts: number;
  high_severity: number;
  alerts: AlertItem[];
  data_label: string;
}

export interface OrderEvent {
  id?: number;
  store_id: string;
  store_name: string;
  city: string;
  item_id: string;
  item_name: string;
  category: string;
  quantity: number;
  unit: string;
  revenue_inr: number;
  channel: string;
  timestamp: string;
}

export interface RestockPlanItem {
  item_id: string;
  item_name: string;
  category: string;
  unit: string;
  on_hand: number;
  forecast_p10: number;
  forecast_mid: number;
  forecast_p90: number;
  perishability_days: number;
  unit_cost_inr: number;
  unit_margin_inr: number;
  critical_ratio: number;
  range_strategy: string;
  target_stock: number;
  order_qty: number;
  order_cost_inr: number;
  stockout_risk_inr: number;
  waste_risk_inr: number;
  total_risk_inr: number;
  priority: "urgent" | "recommended" | "watch_overstock" | "hold";
}

export interface RestockPlanResponse {
  store_id: string;
  store_name: string;
  city: string;
  budget_inr: number | null;
  total_order_units: number;
  total_order_cost_inr: number;
  total_risk_addressed_inr: number;
  urgent_count: number;
  items_to_skip_today: Array<{
    item_id: string;
    item_name: string;
    on_hand: number;
    waste_risk_inr: number;
  }>;
  items: RestockPlanItem[];
  methodology: string;
  data_label: string;
}

export interface WhatIfResponse {
  store_id: string;
  store_name: string;
  item_id: string;
  item_name: string;
  category: string;
  unit: string;
  on_hand: number;
  baseline: {
    total_predicted: number;
    total_p10: number;
    total_p50: number;
    total_p90: number;
    recommended_stock: number;
    shortfall_units: number;
    stockout_risk_inr: number;
  };
  scenario: {
    total_predicted_24h: number;
    total_p10_24h: number;
    total_p50_24h: number;
    total_p90_24h: number;
    required_cover_units: number;
    recommended_stock: number;
    shortfall_units: number;
    stockout_risk_inr: number;
  };
  delta_units_24h: number;
  delta_pct: number;
  extra_units_to_order: number;
  summary: string;
  hourly: Array<{
    timestamp: string;
    hour: number;
    baseline_predicted: number;
    scenario_predicted: number;
    scenario_p10: number;
    scenario_p90: number;
  }>;
  data_label: string;
}

export interface MonteCarloPoint {
  stock_level: number;
  stockout_probability_pct: number;
  service_level_pct: number;
  expected_sold_units: number;
  expected_shortage_units: number;
  expected_waste_units: number;
  expected_waste_inr: number;
  expected_profit_inr: number;
}

export interface MonteCarloResponse {
  store_id: string;
  store_name: string;
  item_id: string;
  item_name: string;
  category: string;
  unit: string;
  n_simulations: number;
  on_hand: number;
  evaluated_stock_level: number;
  forecast_p10: number;
  forecast_p50: number;
  forecast_p90: number;
  critical_ratio: number;
  current_evaluation: MonteCarloPoint;
  optimal_stock: MonteCarloPoint;
  simulated_mean: number;
  simulated_std: number;
  stock_curve: MonteCarloPoint[];
  histogram: Array<{
    bin_start: number;
    bin_end: number;
    label: string;
    count: number;
    pct: number;
  }>;
  data_label: string;
}

export interface AuthSession {
  access_token: string;
  user: {
    id: number;
    email: string;
    full_name: string;
    role: string;
    default_store_id: string;
  };
}

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

const TOKEN_KEY = "qs_access_token";
const USER_KEY = "qs_user_profile";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): AuthSession["user"] | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function saveSession(session: AuthSession) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(TOKEN_KEY, session.access_token);
  window.localStorage.setItem(USER_KEY, JSON.stringify(session.user));
}

export function clearSession() {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(USER_KEY);
}

async function request<T>(path: string, init?: RequestInit, timeoutMs = 15000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const token = getStoredToken();
  try {
    const headers: Record<string, string> = {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...((init?.headers as Record<string, string>) || {}),
    };
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
      signal: controller.signal,
      cache: "no-store",
    });
    if (!res.ok) {
      const detail = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(detail.detail || `Request failed (${res.status})`);
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export const api = {
  health: (timeoutMs = 8000) =>
    request<{ status: string; models_loaded: boolean; naive_wape_pct: number; xgboost_wape_pct: number }>(
      "/health",
      undefined,
      timeoutMs
    ),
  demoLogin: () => request<AuthSession>("/auth/demo", { method: "POST" }),
  catalog: () => request<CatalogResponse>("/meta/catalog"),
  forecast: (storeId: string, itemId: string, horizon = 24, rainMm?: number, isPromo?: boolean) => {
    const q = new URLSearchParams({ store_id: storeId, item_id: itemId, horizon_hours: String(horizon) });
    if (rainMm !== undefined) q.set("rain_mm", String(rainMm));
    if (isPromo !== undefined) q.set("is_promo", String(isPromo));
    return request<ForecastResponse>(`/forecast?${q.toString()}`);
  },
  explain: (storeId: string, itemId: string, hourOffset = 12, rainMm?: number, isPromo?: boolean) => {
    const q = new URLSearchParams({ store_id: storeId, item_id: itemId, hour_offset: String(hourOffset) });
    if (rainMm !== undefined) q.set("rain_mm", String(rainMm));
    if (isPromo !== undefined) q.set("is_promo", String(isPromo));
    return request<ExplainResponse>(`/explain?${q.toString()}`);
  },
  inventory: (storeId: string) => request<InventoryResponse>(`/inventory?store_id=${storeId}`),
  alerts: (storeId?: string, limit = 16) =>
    request<AlertsResponse>(`/alerts?limit=${limit}${storeId ? `&store_id=${storeId}` : ""}`),
  simulateOrders: (storeId: string, count = 4) =>
    request<{ created_count: number; orders: OrderEvent[] }>(
      `/orders/simulate?store_id=${storeId}&count=${count}`,
      { method: "POST" }
    ),
  recentOrders: (storeId: string, limit = 10) =>
    request<{ count: number; total_revenue_inr: number; orders: OrderEvent[] }>(
      `/orders/recent?store_id=${storeId}&limit=${limit}`
    ),
  restockPlan: (storeId: string, maxItems = 15, budgetInr?: number) => {
    const q = new URLSearchParams({ store_id: storeId, max_items: String(maxItems) });
    if (budgetInr && budgetInr > 0) q.set("budget_inr", String(budgetInr));
    return request<RestockPlanResponse>(`/restock-plan?${q.toString()}`);
  },
  whatIf: (payload: {
    store_id: string;
    item_id: string;
    demand_change_pct: number;
    rain_mm: number;
    supplier_delay_hours: number;
    festival_toggle: boolean;
  }) => request<WhatIfResponse>("/what-if", { method: "POST", body: JSON.stringify(payload) }),
  monteCarlo: (payload: { store_id: string; item_id: string; n_sims?: number; stock_level?: number }) =>
    request<MonteCarloResponse>("/monte-carlo", { method: "POST", body: JSON.stringify(payload) }),
  gutVsAi: () => request<typeof import("@/data/gut_vs_ai_backtest.json")>("/gut-vs-ai"),
  uploadForecast: (file: File, horizonDays = 7) => {
    const form = new FormData();
    form.append("file", file);
    return request<Record<string, unknown>>(`/upload-forecast?horizon_days=${horizonDays}`, {
      method: "POST",
      body: form,
    });
  },
  copilotChat: (payload: { message: string; store_id: string; language: "en" | "hi" | "te" }) =>
    request<CopilotChatResponse>("/copilot/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  copilotBriefing: (storeId: string) =>
    request<MorningBriefingResponse>(`/copilot/briefing?store_id=${storeId}`),
  stats: () =>
    request<{
      privacy: string;
      counters: { visits: number; demo_logins: number; copilot_questions: number; csv_uploads: number };
      data_label: string;
    }>("/stats"),
  trackVisit: () => request<{ event: string; count: number }>("/stats/track?event=visits", { method: "POST" }),
};

export interface CopilotCard {
  type: "forecast_chart" | "shap_panel" | "risk_meter" | "restock_table" | "what_if_card" | "gut_vs_ai_card";
  data: Record<string, unknown>;
}

export interface CopilotAction {
  id: string;
  label: string;
  store_id?: string;
  item_id?: string;
}

export interface CopilotChatResponse {
  channel: string;
  reply: string;
  language: "en" | "hi" | "te";
  provider: string;
  based_on: string[];
  cards: CopilotCard[];
  actions: CopilotAction[];
  guardrail_triggered: boolean;
  data_label: string;
}

export interface MorningBriefingResponse {
  date: string;
  store_id: string;
  store_name: string;
  city: string;
  weather: { source: string; temp_max_c: number; rain_mm: number; rain_prob_pct: number };
  festival_active: boolean;
  festival_name: string | null;
  festival_effect: string;
  top_5_restock: Array<{
    item_id: string;
    item_name: string;
    unit: string;
    on_hand: number;
    range: string;
    order_qty: number;
    priority: string;
  }>;
  items_to_skip: Array<{ item_id: string; item_name: string; on_hand: number; waste_risk_inr: number }>;
  risk_warning: string;
  based_on: string[];
  data_label: string;
}
