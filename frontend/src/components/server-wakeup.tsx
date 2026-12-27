"use client";

import { useEffect, useState } from "react";
import { Loader2, ServerCrash, Wifi } from "lucide-react";
import { api } from "@/lib/api";

export function ServerWakeupBanner() {
  const [status, setStatus] = useState<"checking" | "waking" | "online" | "offline">("online");

  useEffect(() => {
    let active = true;
    const wakeTimer = setTimeout(() => {
      if (active) setStatus("waking");
    }, 1800);

    api
      .health(12000)
      .then(() => {
        clearTimeout(wakeTimer);
        if (active) setStatus("online");
      })
      .catch(() => {
        clearTimeout(wakeTimer);
        if (active) setStatus("offline");
      });

    return () => {
      active = false;
      clearTimeout(wakeTimer);
    };
  }, []);

  if (status === "online" || status === "checking") return null;

  return (
    <div className="fixed bottom-4 left-4 z-40 max-w-xs sm:max-w-sm">
      <div className="glass-strong flex items-start gap-3 rounded-2xl border border-violet-500/30 p-3.5">
        {status === "waking" ? (
          <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-cyan-400" />
        ) : (
          <ServerCrash className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
        )}
        <div className="min-w-0 text-xs">
          <p className="font-semibold text-foreground flex items-center gap-1.5">
            {status === "waking" ? (
              <>
                <Wifi className="h-3 w-3 text-cyan-400" /> Waking up the server...
              </>
            ) : (
              "Live API offline — showing real saved metrics"
            )}
          </p>
          <p className="mt-0.5 text-muted-foreground leading-relaxed">
            {status === "waking"
              ? "Free-tier hosting spins down when idle. First boot usually takes ~20–40 seconds."
              : "Start the FastAPI backend on localhost:8000 for interactive forecasts & simulations."}
          </p>
        </div>
      </div>
    </div>
  );
}
