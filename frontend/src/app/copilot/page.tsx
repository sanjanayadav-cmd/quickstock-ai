import { Badge } from "@/components/ui/badge";
import { KiranaCopilotPanel } from "@/components/kirana-copilot";

export default function CopilotPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-6 sm:px-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <Badge variant="default">Kirana Copilot · WebChat Primary</Badge>
          <h1 className="mt-1 text-2xl font-bold tracking-tight">Full-Screen AI Assistant</h1>
          <p className="text-xs text-muted-foreground">
            Speak or type in English, हिंदी, or తెలుగు. Every number comes strictly from real backend tools.
          </p>
        </div>
      </div>
      <KiranaCopilotPanel fullScreen />
    </div>
  );
}
