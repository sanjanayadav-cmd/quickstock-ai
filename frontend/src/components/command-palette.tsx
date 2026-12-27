"use client";

import { useEffect, useState } from "react";
import { Command } from "cmdk";
import { useRouter } from "next/navigation";
import {
  BarChart3,
  Brain,
  Home,
  Info,
  LayoutDashboard,
  Search,
  Sliders,
  Sparkles,
  Store,
} from "lucide-react";
import { useApp } from "./providers";
import { api, type StoreSpec } from "@/lib/api";

const NAV_ITEMS = [
  { label: "Home", href: "/", icon: Home, hint: "Landing & metrics" },
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard, hint: "Live orders, map & forecast" },
  { label: "Explain (SHAP)", href: "/explain", icon: Brain, hint: "Why the model predicts it" },
  { label: "What-If Simulator", href: "/what-if", icon: Sliders, hint: "Rain, festival & delay sliders" },
  { label: "Gut vs AI & Monte Carlo", href: "/gut-vs-ai", icon: BarChart3, hint: "Backtest & 1,000-run risk" },
  { label: "About & Methodology", href: "/about", icon: Info, hint: "Synthetic data & limitations" },
];

export function CommandPalette() {
  const { cmdOpen, setCmdOpen, setSelectedStore } = useApp();
  const router = useRouter();
  const [stores, setStores] = useState<StoreSpec[]>([]);

  useEffect(() => {
    if (!cmdOpen || stores.length > 0) return;
    api
      .catalog()
      .then((c) => setStores(c.stores))
      .catch(() => {});
  }, [cmdOpen, stores.length]);

  if (!cmdOpen) return null;

  const go = (href: string) => {
    setCmdOpen(false);
    router.push(href);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 backdrop-blur-sm p-4 pt-[12vh]"
      onClick={() => setCmdOpen(false)}
    >
      <div
        className="glass-strong w-full max-w-lg overflow-hidden rounded-2xl border border-border/90"
        onClick={(e) => e.stopPropagation()}
      >
        <Command className="w-full">
          <div className="flex items-center border-b border-border/70 px-3">
            <Search className="mr-2 h-4 w-4 text-muted-foreground" />
            <Command.Input
              autoFocus
              placeholder="Jump to a page or switch store..."
              className="h-12 w-full bg-transparent text-sm outline-none placeholder:text-muted-foreground"
            />
            <kbd className="rounded bg-muted px-1.5 py-0.5 text-[10px] font-mono text-muted-foreground">
              ESC
            </kbd>
          </div>
          <Command.List className="max-h-80 overflow-y-auto p-2">
            <Command.Empty className="py-6 text-center text-sm text-muted-foreground">
              No matching pages or stores.
            </Command.Empty>

            <Command.Group heading="Pages" className="px-1 py-1 text-[11px] font-medium text-muted-foreground">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                return (
                  <Command.Item
                    key={item.href}
                    value={`${item.label} ${item.hint}`}
                    onSelect={() => go(item.href)}
                    className="flex cursor-pointer items-center justify-between rounded-xl px-3 py-2.5 text-sm text-foreground aria-selected:bg-violet-500/15 aria-selected:text-violet-300"
                  >
                    <span className="flex items-center gap-2.5">
                      <Icon className="h-4 w-4 text-cyan-400" />
                      {item.label}
                    </span>
                    <span className="text-[11px] text-muted-foreground">{item.hint}</span>
                  </Command.Item>
                );
              })}
            </Command.Group>

            <Command.Group heading="Copilot (Milestone 4)" className="px-1 py-1 text-[11px] font-medium text-muted-foreground">
              <Command.Item
                value="Kirana Copilot voice AI assistant"
                onSelect={() => go("/dashboard?copilot=soon")}
                className="flex cursor-pointer items-center justify-between rounded-xl px-3 py-2.5 text-sm text-foreground aria-selected:bg-violet-500/15"
              >
                <span className="flex items-center gap-2.5">
                  <Sparkles className="h-4 w-4 text-violet-400" />
                  Kirana Copilot (Voice + EN/HI/TE)
                </span>
                <span className="text-[11px] text-muted-foreground">Next milestone</span>
              </Command.Item>
            </Command.Group>

            {stores.length > 0 && (
              <Command.Group heading="Switch Store" className="px-1 py-1 text-[11px] font-medium text-muted-foreground">
                {stores.map((s) => (
                  <Command.Item
                    key={s.store_id}
                    value={`${s.store_id} ${s.name} ${s.city}`}
                    onSelect={() => {
                      setSelectedStore(s.store_id);
                      setCmdOpen(false);
                      router.push("/dashboard");
                    }}
                    className="flex cursor-pointer items-center justify-between rounded-xl px-3 py-2 text-sm text-foreground aria-selected:bg-cyan-500/15"
                  >
                    <span className="flex items-center gap-2">
                      <Store className="h-3.5 w-3.5 text-muted-foreground" />
                      {s.name}
                    </span>
                    <span className="text-[11px] font-mono text-muted-foreground">{s.city}</span>
                  </Command.Item>
                ))}
              </Command.Group>
            )}
          </Command.List>
        </Command>
      </div>
    </div>
  );
}
