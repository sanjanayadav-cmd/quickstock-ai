"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import {
  AlertTriangle,
  Bot,
  CloudSun,
  Download,
  Maximize2,
  Mic,
  MicOff,
  Send,
  Sparkles,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis } from "recharts";
import { toast } from "sonner";
import { useApp } from "./providers";
import {
  api,
  type CopilotAction,
  type CopilotCard,
  type ExplainResponse,
  type ForecastResponse,
  type MonteCarloResponse,
  type MorningBriefingResponse,
  type RestockPlanResponse,
  type WhatIfResponse,
} from "@/lib/api";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { formatINR } from "@/lib/utils";

type Lang = "en" | "hi" | "te";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  basedOn?: string[];
  provider?: string;
  cards?: CopilotCard[];
  actions?: CopilotAction[];
  briefing?: MorningBriefingResponse;
}

const LANG_META: Record<Lang, { label: string; speechCode: string; welcome: string }> = {
  en: { label: "EN", speechCode: "en-IN", welcome: "Ask me about forecasts, stockout risks, rain, or festivals." },
  hi: { label: "हिंदी", speechCode: "hi-IN", welcome: "मुझसे पूर्वानुमान, स्टॉकआउट जोखिम, बारिश या त्योहार के बारे में पूछें।" },
  te: { label: "తెలుగు", speechCode: "te-IN", welcome: "అంచనాలు, స్టాకౌట్ రిస్క్, వర్షం లేదా పండుగల గురించి అడగండి." },
};

const SUGGESTIONS: Record<Lang, string[]> = {
  en: [
    "Why will milk run out tomorrow?",
    "What if it rains for noodles?",
    "What should I skip this festival?",
    "Simulate milk tomorrow 1,000 times",
    "Compare Gut vs AI",
  ],
  hi: [
    "कल दूध का अनुमान क्या है?",
    "बारिश में नूडल्स का क्या होगा?",
    "इस त्योहार पर क्या छोड़ें?",
  ],
  te: [
    "రేపు పాలు డిమాండ్ ఎంత?",
    "వర్షం పడితే నూడుల్స్ ఎలా ఉంటాయి?",
    "ఈ పండుగలో ఏవి స్కిప్ చేయాలి?",
  ],
};

function RichCard({ card }: { card: CopilotCard }) {
  if (card.type === "forecast_chart") {
    const fc = card.data as unknown as ForecastResponse;
    return (
      <div className="mt-2 rounded-xl border border-violet-500/30 bg-background/60 p-3">
        <div className="flex items-center justify-between text-[11px] mb-2">
          <span className="font-semibold">{fc.item_name} (24h Range)</span>
          <Badge variant="cyan" className="font-mono">
            {fc.total_p10}–{fc.total_p90}
          </Badge>
        </div>
        <div className="h-28 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={fc.points.slice(0, 24).map((p) => ({ h: `${p.hour}h`, p10: p.p10, mid: p.p50, p90: p.p90 }))}>
              <XAxis dataKey="h" stroke="#64748b" fontSize={9} interval={5} tickLine={false} />
              <Tooltip contentStyle={{ background: "#0f172a", borderRadius: "8px", fontSize: "11px" }} />
              <Area type="monotone" dataKey="p90" stroke="#06b6d4" fill="#06b6d4" fillOpacity={0.18} />
              <Area type="monotone" dataKey="mid" stroke="#a78bfa" strokeWidth={2} fill="none" />
              <Area type="monotone" dataKey="p10" stroke="#64748b" strokeDasharray="3 3" fill="none" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <p className="mt-1.5 text-[10px] text-muted-foreground">
          Smart stock pick: <strong className="num text-foreground">{fc.recommended_stock} {fc.unit}</strong>
        </p>
      </div>
    );
  }

  if (card.type === "shap_panel") {
    const ex = card.data as unknown as ExplainResponse;
    return (
      <div className="mt-2 rounded-xl border border-cyan-500/30 bg-background/60 p-3 space-y-1.5">
        <p className="text-[11px] font-semibold flex items-center gap-1">
          <Sparkles className="h-3 w-3 text-cyan-400" /> SHAP Drivers · {ex.item_name}
        </p>
        {ex.contributions.slice(0, 4).map((c) => (
          <div key={c.feature} className="flex items-center justify-between text-[11px] gap-2">
            <span className="truncate text-muted-foreground">{c.label}</span>
            <span className={`num font-semibold shrink-0 ${c.shap_value >= 0 ? "text-cyan-400" : "text-rose-400"}`}>
              {c.shap_value >= 0 ? "+" : ""}{c.shap_value.toFixed(2)}
            </span>
          </div>
        ))}
      </div>
    );
  }

  if (card.type === "risk_meter") {
    const mc = card.data as unknown as MonteCarloResponse;
    const p = mc.current_evaluation.stockout_probability_pct;
    return (
      <div className="mt-2 rounded-xl border border-amber-500/30 bg-background/60 p-3 space-y-2">
        <div className="flex items-center justify-between text-[11px]">
          <span className="font-semibold">Stockout Risk ({mc.n_simulations} runs)</span>
          <span className={`num font-bold ${p >= 40 ? "text-rose-400" : p >= 15 ? "text-amber-400" : "text-emerald-400"}`}>
            {p.toFixed(1)}%
          </span>
        </div>
        <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
          <div
            className={`h-full ${p >= 40 ? "bg-rose-500" : p >= 15 ? "bg-amber-400" : "bg-emerald-400"}`}
            style={{ width: `${Math.min(100, Math.max(3, p))}%` }}
          />
        </div>
        <p className="text-[10px] text-muted-foreground">
          Current: <strong className="num text-foreground">{mc.on_hand}</strong> · Optimal: <strong className="num text-emerald-400">{mc.optimal_stock.stock_level} {mc.unit}</strong>
        </p>
      </div>
    );
  }

  if (card.type === "restock_table") {
    const rp = card.data as unknown as RestockPlanResponse;
    return (
      <div className="mt-2 rounded-xl border border-violet-500/30 bg-background/60 p-3 overflow-x-auto">
        <p className="text-[11px] font-semibold mb-2">
          Top Restock Actions · {rp.store_name}
        </p>
        <table className="w-full text-[10px]">
          <thead>
            <tr className="border-b border-border/60 text-muted-foreground text-left">
              <th className="pb-1">Item</th>
              <th className="pb-1 text-right">Order</th>
              <th className="pb-1 text-right">Risk</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border/40">
            {rp.items.slice(0, 5).map((r) => (
              <tr key={r.item_id}>
                <td className="py-1 pr-2 truncate max-w-[140px]">{r.item_name}</td>
                <td className="py-1 text-right num text-cyan-400 font-semibold">
                  {r.order_qty > 0 ? `+${r.order_qty}` : "Skip"}
                </td>
                <td className="py-1 text-right num">{formatINR(r.total_risk_inr)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  if (card.type === "what_if_card") {
    const wi = card.data as unknown as WhatIfResponse;
    return (
      <div className="mt-2 rounded-xl border border-cyan-500/30 bg-background/60 p-3 text-[11px] grid grid-cols-3 gap-2 text-center">
        <div>
          <p className="text-muted-foreground text-[9px]">Baseline</p>
          <p className="num font-bold">{wi.baseline.total_predicted}</p>
        </div>
        <div>
          <p className="text-muted-foreground text-[9px]">Scenario</p>
          <p className="num font-bold text-cyan-400">{wi.scenario.total_predicted_24h}</p>
        </div>
        <div>
          <p className="text-muted-foreground text-[9px]">Shift</p>
          <p className="num font-bold text-violet-400">{wi.delta_pct >= 0 ? "+" : ""}{wi.delta_pct}%</p>
        </div>
      </div>
    );
  }

  return null;
}

export function KiranaCopilotPanel({ fullScreen = false }: { fullScreen?: boolean }) {
  const router = useRouter();
  const { selectedStore } = useApp();
  const [open, setOpen] = useState(fullScreen);
  const [lang, setLang] = useState<Lang>("en");
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [ttsEnabled, setTtsEnabled] = useState(true);
  const [briefingLoadedFor, setBriefingLoadedFor] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open || briefingLoadedFor === selectedStore) return;
    setBriefingLoadedFor(selectedStore);
    api
      .copilotBriefing(selectedStore)
      .then((br) => {
        setMessages((prev) => [
          {
            id: `brief-${br.store_id}-${Date.now()}`,
            role: "assistant",
            text: `Good morning! Here's today's briefing for **${br.store_name}** (${br.city}).`,
            basedOn: br.based_on,
            briefing: br,
          },
          ...prev.filter((m) => !m.briefing),
        ]);
      })
      .catch(() => {
        setMessages((prev) =>
          prev.length
            ? prev
            : [
                {
                  id: "welcome-fallback",
                  role: "assistant",
                  text: "Start the FastAPI backend to load today's live Morning Briefing and run tool-verified answers.",
                  basedOn: ["offline_fallback"],
                },
              ]
        );
      });
  }, [open, selectedStore, briefingLoadedFor]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, loading]);

  const speak = (text: string, targetLang: Lang) => {
    if (!ttsEnabled || typeof window === "undefined" || !("speechSynthesis" in window)) return;
    const clean = text.replace(/\*\*/g, "").replace(/[•|]/g, ". ");
    const utter = new SpeechSynthesisUtterance(clean);
    utter.lang = LANG_META[targetLang].speechCode;
    utter.rate = 1.0;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utter);
  };

  const sendMessage = async (raw?: string) => {
    const text = (raw ?? input).trim();
    if (!text || loading) return;
    setInput("");
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: "user", text }]);
    setLoading(true);
    try {
      const res = await api.copilotChat({ message: text, store_id: selectedStore, language: lang });
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: res.reply,
          basedOn: res.based_on,
          provider: res.provider,
          cards: res.cards,
          actions: res.actions,
        },
      ]);
      speak(res.reply, res.language);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Copilot request failed");
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: "assistant",
          text: "Couldn't reach the backend API right now. Please make sure FastAPI is running on port 8000.",
          basedOn: ["error_fallback"],
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const toggleVoice = () => {
    if (typeof window === "undefined") return;
    const w = window as unknown as {
      SpeechRecognition?: new () => {
        lang: string;
        interimResults: boolean;
        onresult: (ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
        onerror: () => void;
        onend: () => void;
        start: () => void;
      };
      webkitSpeechRecognition?: new () => {
        lang: string;
        interimResults: boolean;
        onresult: (ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
        onerror: () => void;
        onend: () => void;
        start: () => void;
      };
    };
    const SpeechRec = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!SpeechRec) {
      toast.info("Voice input not supported in this browser — type your question instead.");
      return;
    }
    const rec = new SpeechRec();
    rec.lang = LANG_META[lang].speechCode;
    rec.interimResults = false;
    setListening(true);
    rec.onresult = (ev) => {
      const transcript = ev.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        setInput(transcript);
        sendMessage(transcript);
      }
    };
    rec.onerror = () => {
      setListening(false);
      toast.error("Could not capture speech — please try typing.");
    };
    rec.onend = () => setListening(false);
    rec.start();
  };

  const handleAction = async (action: CopilotAction) => {
    if (action.id === "create_restock_plan") {
      sendMessage("Create a restock plan for my store");
    } else if (action.id === "apply_what_if") {
      if (!fullScreen) setOpen(false);
      router.push("/what-if");
    } else if (action.id === "download_csv") {
      try {
        const rp = await api.restockPlan(selectedStore, 25);
        const header = "item_id,item_name,on_hand,forecast_p10,forecast_p90,order_qty,order_cost_inr\n";
        const body = rp.items
          .map((r) => `${r.item_id},"${r.item_name}",${r.on_hand},${r.forecast_p10},${r.forecast_p90},${r.order_qty},${r.order_cost_inr}`)
          .join("\n");
        const blob = new Blob([header + body], { type: "text/csv;charset=utf-8;" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `copilot-restock-${selectedStore}.csv`;
        a.click();
        URL.revokeObjectURL(url);
        toast.success("Downloaded restock plan CSV");
      } catch {
        toast.error("Could not export CSV");
      }
    }
  };

  const panelContent = (
    <div
      className={
        fullScreen
          ? "glass flex flex-col rounded-3xl border border-violet-500/30 h-[calc(100vh-11rem)] max-h-[820px] w-full overflow-hidden"
          : "glass-strong flex flex-col rounded-3xl border border-violet-500/35 w-[calc(100vw-2rem)] sm:w-[420px] h-[600px] max-h-[82vh] shadow-2xl shadow-violet-950/50 overflow-hidden"
      }
    >
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border/70 px-4 py-3 bg-gradient-to-r from-violet-600/15 via-transparent to-cyan-500/15">
        <div className="flex items-center gap-2.5">
          <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-brand-gradient text-white">
            <Bot className="h-4.5 w-4.5" />
            <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full bg-emerald-400 ring-2 ring-background" />
          </div>
          <div>
            <p className="text-sm font-bold leading-none">Kirana Copilot</p>
            <p className="text-[10px] text-muted-foreground mt-0.5">Tool-grounded · Zero hallucination</p>
          </div>
        </div>
        <div className="flex items-center gap-1">
          {(["en", "hi", "te"] as Lang[]).map((code) => (
            <button
              key={code}
              onClick={() => setLang(code)}
              className={`rounded-md px-1.5 py-1 text-[10px] font-semibold transition-colors ${
                lang === code ? "bg-violet-500 text-white" : "text-muted-foreground hover:bg-muted"
              }`}
            >
              {LANG_META[code].label}
            </button>
          ))}
          <button
            onClick={() => setTtsEnabled((v) => !v)}
            aria-label="Toggle voice read-aloud"
            className="ml-1 rounded-lg p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground"
          >
            {ttsEnabled ? <Volume2 className="h-3.5 w-3.5 text-cyan-400" /> : <VolumeX className="h-3.5 w-3.5" />}
          </button>
          {!fullScreen && (
            <>
              <button
                onClick={() => {
                  setOpen(false);
                  router.push("/copilot");
                }}
                aria-label="Open full-screen Copilot"
                className="rounded-lg p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <Maximize2 className="h-3.5 w-3.5" />
              </button>
              <button
                onClick={() => setOpen(false)}
                aria-label="Close Copilot"
                className="rounded-lg p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <X className="h-4 w-4" />
              </button>
            </>
          )}
        </div>
      </div>

      {/* Messages */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto p-3.5 space-y-3">
        {messages.map((m) => (
          <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <div
              className={`max-w-[92%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed ${
                m.role === "user"
                  ? "bg-brand-gradient text-white"
                  : "border border-border/70 bg-muted/40 text-foreground"
              }`}
            >
              <p className="whitespace-pre-line">{m.text.replace(/\*\*/g, "")}</p>

              {/* Morning Briefing Card */}
              {m.briefing && (
                <div className="mt-2.5 space-y-2 rounded-xl border border-violet-500/30 bg-background/60 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold flex items-center gap-1.5 text-[11px]">
                      <CloudSun className="h-3.5 w-3.5 text-amber-400" />
                      {m.briefing.weather.temp_max_c}°C · {m.briefing.weather.rain_prob_pct}% rain
                    </span>
                    <Badge variant={m.briefing.festival_active ? "amber" : "outline"}>
                      {m.briefing.festival_name || "Regular day"}
                    </Badge>
                  </div>
                  <p className="text-[11px] text-muted-foreground">{m.briefing.festival_effect}</p>
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-wide text-cyan-400 mb-1">
                      Top Restock Items (Ranges)
                    </p>
                    <ul className="space-y-1 text-[11px]">
                      {m.briefing.top_5_restock.map((it) => (
                        <li key={it.item_id} className="flex justify-between gap-2">
                          <span className="truncate">{it.item_name}</span>
                          <span className="num text-muted-foreground shrink-0">
                            [{it.range}] · <strong className="text-emerald-400">+{it.order_qty}</strong>
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                  {m.briefing.items_to_skip.length > 0 && (
                    <p className="text-[10px] text-muted-foreground">
                      <strong className="text-foreground">Skip today:</strong>{" "}
                      {m.briefing.items_to_skip.map((s) => s.item_name).join(", ")}
                    </p>
                  )}
                  <p className="text-[10px] text-amber-300 flex items-start gap-1">
                    <AlertTriangle className="h-3 w-3 shrink-0 mt-0.5" />
                    {m.briefing.risk_warning}
                  </p>
                </div>
              )}

              {/* Rich Tool Cards */}
              {m.cards?.map((card, i) => <RichCard key={i} card={card} />)}

              {/* Action Buttons */}
              {m.actions && m.actions.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {m.actions.map((act) => (
                    <button
                      key={act.id}
                      onClick={() => handleAction(act)}
                      className="inline-flex items-center gap-1 rounded-lg border border-cyan-500/35 bg-cyan-500/10 px-2.5 py-1 text-[10px] font-medium text-cyan-300 hover:bg-cyan-500/20"
                    >
                      {act.id === "download_csv" && <Download className="h-3 w-3" />}
                      {act.label}
                    </button>
                  ))}
                </div>
              )}

              {/* Grounding Line */}
              {m.basedOn && m.basedOn.length > 0 && (
                <p className="mt-2 pt-1.5 border-t border-border/40 text-[9.5px] font-mono text-muted-foreground">
                  Based on: {m.basedOn.join(" · ")}
                </p>
              )}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="rounded-2xl border border-border/60 bg-muted/40 px-3.5 py-2.5 text-xs text-muted-foreground animate-pulse">
              Running backend tools…
            </div>
          </div>
        )}
      </div>

      {/* Suggested Question Chips */}
      <div className="flex gap-1.5 overflow-x-auto px-3 pb-2 no-scrollbar">
        {SUGGESTIONS[lang].map((q) => (
          <button
            key={q}
            onClick={() => sendMessage(q)}
            className="shrink-0 rounded-full border border-border/70 bg-muted/40 px-2.5 py-1 text-[10px] text-muted-foreground hover:border-violet-500/50 hover:text-foreground transition-colors"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Input + Voice Orb */}
      <div className="border-t border-border/70 p-2.5 flex items-center gap-2 bg-background/50">
        <button
          type="button"
          onClick={toggleVoice}
          aria-label="Voice input"
          className={`relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full transition-all ${
            listening
              ? "bg-rose-500 text-white shadow-lg shadow-rose-500/50 animate-pulse"
              : "bg-violet-500/15 text-violet-400 hover:bg-violet-500/25 border border-violet-500/30"
          }`}
        >
          {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
          {listening && (
            <span className="absolute inset-0 rounded-full border-2 border-rose-400 animate-ping" />
          )}
        </button>

        <input
          value={input}
          maxLength={600}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              sendMessage();
            }
          }}
          placeholder={LANG_META[lang].welcome}
          className="h-9 flex-1 rounded-xl border border-border/70 bg-muted/40 px-3 text-xs outline-none focus:ring-2 focus:ring-violet-500/50"
        />

        <Button size="icon" onClick={() => sendMessage()} disabled={loading || !input.trim()} aria-label="Send message">
          <Send className="h-3.5 w-3.5" />
        </Button>
      </div>
    </div>
  );

  if (fullScreen) return panelContent;

  return (
    <div className="fixed bottom-4 right-4 z-40">
      <AnimatePresence mode="wait">
        {open ? (
          <motion.div
            key="copilot-open"
            initial={{ opacity: 0, scale: 0.92, y: 16 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.92, y: 16 }}
            transition={{ duration: 0.2 }}
          >
            {panelContent}
          </motion.div>
        ) : (
          <motion.button
            key="copilot-fab"
            initial={{ opacity: 0, scale: 0.85 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.85 }}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.96 }}
            onClick={() => setOpen(true)}
            aria-label="Open Kirana Copilot"
            className="flex items-center gap-2 rounded-full bg-brand-gradient px-4 py-3 text-sm font-semibold text-white shadow-xl shadow-violet-600/35"
          >
            <Sparkles className="h-4 w-4" />
            <span>Copilot</span>
          </motion.button>
        )}
      </AnimatePresence>
    </div>
  );
}
