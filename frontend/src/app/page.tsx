"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  Brain,
  CheckCircle2,
  CloudRain,
  Dice5,
  MessageSquareText,
  ShieldAlert,
  Sliders,
  Sparkles,
  TrendingDown,
} from "lucide-react";
import {
  Area,
  AreaChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import {
  REAL_BACKTEST,
  REAL_METRICS,
  SPOILAGE_COST_REDUCTION_PCT,
  STOCKOUT_COST_REDUCTION_PCT,
  WAPE_REDUCTION_PCT,
} from "@/data/realMetrics";
import { api, saveSession } from "@/lib/api";
import { useApp } from "@/components/providers";
import { formatINR, formatNumber } from "@/lib/utils";

const HERO_PREVIEW_DATA = [
  { h: "06h", p10: 5, mid: 8, p90: 11 },
  { h: "08h", p10: 11, mid: 15, p90: 19 },
  { h: "10h", p10: 8, mid: 11, p90: 15 },
  { h: "12h", p10: 7, mid: 10, p90: 13 },
  { h: "15h", p10: 9, mid: 13, p90: 17 },
  { h: "18h", p10: 14, mid: 19, p90: 25 },
  { h: "20h", p10: 12, mid: 16, p90: 21 },
  { h: "22h", p10: 5, mid: 8, p90: 11 },
];

const FEATURES = [
  {
    icon: BarChart3,
    title: "Ranges, not fake precision",
    desc: "Quantile XGBoost outputs P10, P50, and P90 bands so milk stays lean while chips carry smart buffer.",
    href: "/dashboard",
    accent: "text-violet-400 bg-violet-500/15",
  },
  {
    icon: Brain,
    title: "Plain-English SHAP reasons",
    desc: "No black boxes. Every prediction shows exactly how Diwali lift, rain, promos, and last week's pace moved demand.",
    href: "/explain",
    accent: "text-cyan-400 bg-cyan-500/15",
  },
  {
    icon: Sliders,
    title: "What-If Scenario Lab",
    desc: "Drag sliders for heavy rain, demand shocks, supplier delays, or a sudden festival before placing orders.",
    href: "/what-if",
    accent: "text-indigo-400 bg-indigo-500/15",
  },
  {
    icon: Dice5,
    title: "Simulate Tomorrow 1,000×",
    desc: "Vectorized Monte Carlo calibrated to P10–P90 shows stockout odds and the profit-optimal stock level.",
    href: "/gut-vs-ai",
    accent: "text-emerald-400 bg-emerald-500/15",
  },
  {
    icon: CloudRain,
    title: "Festival & Rain Aware",
    desc: "Sweets jump +85% on Diwali while instant noodles dip −22%. Flat '+30% on everything' wastes cash.",
    href: "/gut-vs-ai",
    accent: "text-amber-400 bg-amber-500/15",
  },
  {
    icon: MessageSquareText,
    title: "Multilingual Kirana Copilot",
    desc: "Tool-using AI assistant in English, Hindi, and Telugu that never invents numbers (Milestone 4).",
    href: "/dashboard?copilot=soon",
    accent: "text-rose-400 bg-rose-500/15",
  },
];

export default function LandingPage() {
  const router = useRouter();
  const { setUser } = useApp();
  const [loading, setLoading] = useState(false);

  const launchDemo = async () => {
    setLoading(true);
    try {
      const session = await api.demoLogin();
      saveSession(session);
      setUser(session.user);
      toast.success("Welcome, Demo Manager!");
    } catch {
      toast.info("Opening live UI preview", {
        description: "Start FastAPI backend to connect live models.",
      });
    } finally {
      setLoading(false);
      router.push("/dashboard");
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 sm:px-6">
      {/* Hero Section */}
      <section className="grid items-center gap-10 py-14 lg:grid-cols-12 lg:py-20">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="lg:col-span-7"
        >
          <div className="mb-5 flex flex-wrap items-center gap-2">
            <Badge variant="default">
              <Sparkles className="h-3 w-3" /> Explainable Retail AI
            </Badge>
            <Badge variant="amber">SYNTHETIC DATA · REAL METRICS</Badge>
          </div>

          <h1 className="text-4xl font-extrabold tracking-tight leading-[1.08] sm:text-5xl lg:text-6xl">
            Big companies have forecasting teams.{" "}
            <span className="text-gradient">Small shops have QuickStock.</span>
          </h1>

          <p className="mt-5 max-w-2xl text-base text-muted-foreground sm:text-lg leading-relaxed">
            Tell every kirana and dark store <strong className="text-foreground">what to stock tomorrow</strong>{" "}
            with a <span className="font-mono text-cyan-400">P10–P90</span> range instead of one
            blind guess — and explain <strong className="text-foreground">WHY</strong> in plain
            language.
          </p>

          <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
            <Button size="lg" onClick={launchDemo} disabled={loading}>
              {loading ? "Launching..." : "Try Live Demo"}
              <ArrowRight className="h-4 w-4" />
            </Button>
            <Link href="/gut-vs-ai">
              <Button size="lg" variant="secondary" className="w-full sm:w-auto">
                <MessageSquareText className="h-4 w-4 text-cyan-400" />
                Talk to the Copilot
              </Button>
            </Link>
          </div>

          <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-muted-foreground">
            <span className="flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" /> No signup required
            </span>
            <span className="flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" /> 10 stores × 60 SKUs
            </span>
            <span className="flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" /> Press Ctrl+K anywhere
            </span>
          </div>
        </motion.div>

        {/* Live Dashboard Preview Card */}
        <motion.div
          initial={{ opacity: 0, scale: 0.96 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.55, delay: 0.1 }}
          className="lg:col-span-5"
        >
          <Card className="relative overflow-hidden border-violet-500/30 p-5 sm:p-6">
            <div className="absolute inset-x-0 top-0 h-1 bg-brand-gradient" />
            <div className="flex items-center justify-between gap-2">
              <div>
                <p className="text-[11px] font-mono uppercase tracking-wider text-cyan-400">
                  Illustrative Preview · Range Forecast
                </p>
                <h2 className="text-lg font-bold mt-0.5">Full Cream Milk 500ml</h2>
                <p className="text-xs text-muted-foreground">Sri Lakshmi Kirana · Indiranagar</p>
              </div>
              <Badge variant="emerald">Perishable (2d)</Badge>
            </div>

            <div className="mt-4 h-44 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={HERO_PREVIEW_DATA}>
                  <defs>
                    <linearGradient id="heroBand" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#7c3aed" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#06b6d4" stopOpacity={0.05} />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="h" stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis hide />
                  <Tooltip
                    contentStyle={{
                      background: "rgba(15,23,42,0.92)",
                      border: "1px solid rgba(148,163,184,0.25)",
                      borderRadius: "12px",
                      fontSize: "12px",
                    }}
                  />
                  <Area type="monotone" dataKey="p90" stroke="#06b6d4" strokeWidth={1.5} fill="url(#heroBand)" name="P90 (High)" />
                  <Area type="monotone" dataKey="mid" stroke="#a78bfa" strokeWidth={2.5} fill="none" name="P50 (Median)" />
                  <Area type="monotone" dataKey="p10" stroke="#64748b" strokeDasharray="3 3" fill="none" name="P10 (Low)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            <div className="mt-4 grid grid-cols-3 gap-2.5 text-center">
              <div className="rounded-xl bg-muted/50 p-2.5">
                <p className="text-[10px] text-muted-foreground">Model WAPE</p>
                <p className="num text-base font-bold text-violet-400">
                  {REAL_METRICS.overall.xgboost_point.wape_pct}%
                </p>
              </div>
              <div className="rounded-xl bg-muted/50 p-2.5">
                <p className="text-[10px] text-muted-foreground">Band Coverage</p>
                <p className="num text-base font-bold text-cyan-400">
                  {REAL_METRICS.quantile_calibration.coverage_all_pct}%
                </p>
              </div>
              <div className="rounded-xl bg-muted/50 p-2.5">
                <p className="text-[10px] text-muted-foreground">Cost Saved</p>
                <p className="num text-base font-bold text-emerald-400">
                  {REAL_BACKTEST.overall.money_saved_pct}%
                </p>
              </div>
            </div>
          </Card>
        </motion.div>
      </section>

      {/* Real Metrics Strip from docs/METRICS.md */}
      <section className="py-6">
        <div className="glass grid gap-4 rounded-2xl p-5 sm:grid-cols-2 lg:grid-cols-4">
          <div className="p-2">
            <p className="text-xs text-muted-foreground flex items-center gap-1.5">
              <TrendingDown className="h-3.5 w-3.5 text-violet-400" /> WAPE vs Naive Baseline
            </p>
            <p className="num mt-1 text-3xl font-extrabold text-gradient">
              -{WAPE_REDUCTION_PCT}%
            </p>
            <p className="mt-1 text-[11px] font-mono text-muted-foreground">
              {REAL_METRICS.overall.naive_baseline.wape_pct}% → {REAL_METRICS.overall.xgboost_point.wape_pct}%
            </p>
          </div>
          <div className="p-2">
            <p className="text-xs text-muted-foreground">Gut vs AI Cost Saved (59d)</p>
            <p className="num mt-1 text-3xl font-extrabold text-emerald-400">
              {formatINR(REAL_BACKTEST.overall.money_saved_inr, true)}
            </p>
            <p className="mt-1 text-[11px] font-mono text-muted-foreground">
              {REAL_BACKTEST.overall.money_saved_pct}% lower spoilage + stockout loss
            </p>
          </div>
          <div className="p-2">
            <p className="text-xs text-muted-foreground">Festival WAPE Reduction</p>
            <p className="num mt-1 text-3xl font-extrabold text-cyan-400">
              {REAL_METRICS.festival_days.xgboost_point.wape_pct}%
            </p>
            <p className="mt-1 text-[11px] font-mono text-muted-foreground">
              vs {REAL_METRICS.festival_days.naive_baseline.wape_pct}% naive (incl. Diwali 2026)
            </p>
          </div>
          <div className="p-2">
            <p className="text-xs text-muted-foreground">Unseen Test Rows Evaluated</p>
            <p className="num mt-1 text-3xl font-extrabold text-foreground">
              {formatNumber(REAL_METRICS.split.test_rows)}
            </p>
            <p className="mt-1 text-[11px] font-mono text-muted-foreground">
              Strict 60-day future holdout
            </p>
          </div>
        </div>
      </section>

      {/* Feature Grid */}
      <section className="py-16">
        <div className="max-w-2xl">
          <Badge variant="cyan">Built like a real startup product</Badge>
          <h2 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">
            Every feature answers one shopkeeper question.
          </h2>
          <p className="mt-2 text-sm text-muted-foreground sm:text-base">
            From daily order quantities to festival risk, everything runs on real XGBoost
            quantiles and Newsvendor math.
          </p>
        </div>

        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f, idx) => {
            const Icon = f.icon;
            return (
              <motion.div
                key={f.title}
                initial={{ opacity: 0, y: 18 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.25 }}
                transition={{ duration: 0.4, delay: idx * 0.05 }}
              >
                <Link href={f.href} className="block h-full">
                  <Card className="h-full transition-all duration-200 hover:-translate-y-1 hover:border-violet-500/40">
                    <div className={`inline-flex h-10 w-10 items-center justify-center rounded-xl ${f.accent}`}>
                      <Icon className="h-5 w-5" />
                    </div>
                    <h3 className="mt-4 text-base font-semibold">{f.title}</h3>
                    <p className="mt-2 text-xs text-muted-foreground leading-relaxed">{f.desc}</p>
                  </Card>
                </Link>
              </motion.div>
            );
          })}
        </div>
      </section>

      {/* Gut vs AI Teaser */}
      <section className="py-6">
        <Card className="relative overflow-hidden border-emerald-500/30 p-6 sm:p-10">
          <div className="grid gap-8 lg:grid-cols-12 lg:items-center">
            <div className="lg:col-span-7">
              <Badge variant="emerald">Real 59-Day Held-Out Backtest</Badge>
              <h2 className="mt-3 text-2xl sm:text-3xl font-bold tracking-tight">
                &ldquo;Stock +30% on Diwali&rdquo; vs QuickStock AI
              </h2>
              <p className="mt-3 text-sm text-muted-foreground leading-relaxed">
                Tested across <strong className="text-foreground">{formatNumber(REAL_BACKTEST.period.store_item_days)}</strong>{" "}
                unseen store-item-days ({REAL_BACKTEST.period.start_date} to {REAL_BACKTEST.period.end_date}),
                QuickStock cut spoilage cost by{" "}
                <span className="font-mono text-emerald-400 font-semibold">{SPOILAGE_COST_REDUCTION_PCT}%</span>{" "}
                and stockout cost by{" "}
                <span className="font-mono text-cyan-400 font-semibold">{STOCKOUT_COST_REDUCTION_PCT}%</span>.
              </p>
              <div className="mt-6 flex flex-wrap gap-3">
                <Link href="/gut-vs-ai">
                  <Button>
                    Explore Gut vs AI + Monte Carlo <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
                <Link href="/about">
                  <Button variant="outline">Read How It Works</Button>
                </Link>
              </div>
            </div>

            <div className="lg:col-span-5 grid grid-cols-2 gap-3">
              <div className="rounded-2xl border border-rose-500/25 bg-rose-500/10 p-4">
                <p className="text-[11px] font-mono text-rose-300 flex items-center gap-1">
                  <ShieldAlert className="h-3.5 w-3.5" /> Gut Rule
                </p>
                <p className="num mt-2 text-xl font-bold text-foreground">
                  {formatINR(REAL_BACKTEST.overall.gut.total_error_cost_inr, true)}
                </p>
                <p className="mt-1 text-[11px] text-muted-foreground">
                  Stockout events: <span className="num">{REAL_BACKTEST.overall.gut.stockout_event_rate_pct}%</span>
                </p>
              </div>
              <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-4">
                <p className="text-[11px] font-mono text-emerald-300 flex items-center gap-1">
                  <Sparkles className="h-3.5 w-3.5" /> QuickStock AI
                </p>
                <p className="num mt-2 text-xl font-bold text-emerald-400">
                  {formatINR(REAL_BACKTEST.overall.ai.total_error_cost_inr, true)}
                </p>
                <p className="mt-1 text-[11px] text-muted-foreground">
                  Stockout events: <span className="num">{REAL_BACKTEST.overall.ai.stockout_event_rate_pct}%</span>
                </p>
              </div>
            </div>
          </div>
        </Card>
      </section>
    </div>
  );
}
