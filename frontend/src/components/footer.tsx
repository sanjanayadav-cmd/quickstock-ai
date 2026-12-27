import Link from "next/link";
import { Github, Linkedin, Sparkles } from "lucide-react";
import { LINKEDIN_URL, REPO_URL } from "@/data/realMetrics";

export function Footer() {
  return (
    <footer className="border-t border-border/60 bg-background/60 backdrop-blur-lg mt-20">
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
        <div className="flex flex-col gap-6 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="flex items-center gap-2 font-bold">
              <Sparkles className="h-4 w-4 text-violet-400" />
              <span>
                QuickStock <span className="text-gradient">AI</span>
              </span>
            </div>
            <p className="mt-2 max-w-lg text-xs text-muted-foreground leading-relaxed">
              <strong className="text-amber-500 dark:text-amber-300">SYNTHETIC DATA NOTICE:</strong>{" "}
              All store sales, order feeds, and backtest rupee figures are generated deterministically
              for demonstration using a realistic Indian kirana &amp; dark-store simulator (10 stores
              × 60 SKUs × 18 months). Every accuracy metric is real code output.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs">
            <Link href="/about" className="text-muted-foreground hover:text-foreground transition-colors">
              About &amp; Limitations
            </Link>
            <Link href="/stats" className="text-muted-foreground hover:text-foreground transition-colors">
              Live Stats
            </Link>
            <Link href="/gut-vs-ai" className="text-muted-foreground hover:text-foreground transition-colors">
              Gut vs AI
            </Link>
            <a
              href={REPO_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-1.5 text-muted-foreground hover:text-foreground hover:bg-muted/60 transition-colors"
            >
              <Github className="h-3.5 w-3.5" /> GitHub
            </a>
            <a
              href={LINKEDIN_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-1.5 text-muted-foreground hover:text-foreground hover:bg-muted/60 transition-colors"
            >
              <Linkedin className="h-3.5 w-3.5" /> LinkedIn
            </a>
          </div>
        </div>
      </div>
    </footer>
  );
}
