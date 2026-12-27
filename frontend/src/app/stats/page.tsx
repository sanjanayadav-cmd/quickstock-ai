"use client";

import { useEffect, useState } from "react";
import { BarChart2, Bot, ShieldCheck, Upload, Users } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { formatNumber } from "@/lib/utils";

interface StatsPayload {
  privacy: string;
  counters: {
    visits: number;
    demo_logins: number;
    copilot_questions: number;
    csv_uploads: number;
  };
  data_label: string;
}

export default function StatsPage() {
  const [stats, setStats] = useState<StatsPayload | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .stats()
      .then(setStats)
      .catch(() => setStats(null))
      .finally(() => setLoading(false));
  }, []);

  const cards = [
    { label: "Page Visits", value: stats?.counters.visits ?? 0, icon: BarChart2, color: "text-cyan-400" },
    { label: "Demo Manager Logins", value: stats?.counters.demo_logins ?? 0, icon: Users, color: "text-violet-400" },
    { label: "Copilot Questions", value: stats?.counters.copilot_questions ?? 0, icon: Bot, color: "text-emerald-400" },
    { label: "CSV Forecasts Run", value: stats?.counters.csv_uploads ?? 0, icon: Upload, color: "text-amber-400" },
  ];

  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6 space-y-6">
      <div>
        <Badge variant="emerald">
          <ShieldCheck className="h-3 w-3" /> Privacy-Friendly · Zero Personal Data
        </Badge>
        <h1 className="mt-2 text-3xl font-bold tracking-tight">Live Usage Stats</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Real aggregate counts stored in the app database — no IPs, no emails, no cookies, no trackers.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <Card key={c.label} className="p-5">
              <Icon className={`h-5 w-5 ${c.color}`} />
              {loading ? (
                <Skeleton className="mt-3 h-8 w-16" />
              ) : (
                <p className="num mt-3 text-3xl font-extrabold">{formatNumber(c.value)}</p>
              )}
              <p className="mt-1 text-xs text-muted-foreground">{c.label}</p>
            </Card>
          );
        })}
      </div>

      <Card className="text-xs text-muted-foreground leading-relaxed">
        {stats?.privacy ||
          "Start the FastAPI backend to read real-time aggregate usage counters from SQLite / Neon PostgreSQL."}
      </Card>
    </div>
  );
}
