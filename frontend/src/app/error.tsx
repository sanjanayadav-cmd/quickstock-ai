"use client";

import { AlertTriangle, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="mx-auto flex min-h-[65vh] max-w-xl flex-col items-center justify-center px-4 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-rose-500/15 border border-rose-500/30">
        <AlertTriangle className="h-7 w-7 text-rose-400" />
      </div>
      <h2 className="text-2xl font-bold tracking-tight">Something tripped up</h2>
      <p className="mt-2 text-sm text-muted-foreground">{error.message || "Unexpected rendering error."}</p>
      <Button className="mt-6" onClick={() => reset()}>
        <RefreshCw className="h-4 w-4" /> Try again
      </Button>
    </div>
  );
}
