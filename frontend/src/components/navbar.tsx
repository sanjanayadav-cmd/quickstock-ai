"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { Menu, Moon, Search, Sparkles, Sun, X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "./ui/button";
import { useApp } from "./providers";
import { api, saveSession } from "@/lib/api";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/explain", label: "Explain" },
  { href: "/what-if", label: "What-If" },
  { href: "/gut-vs-ai", label: "Gut vs AI" },
  { href: "/copilot", label: "Copilot" },
  { href: "/about", label: "About" },
];

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, toggleTheme, setCmdOpen, user, setUser } = useApp();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);

  const handleDemo = async () => {
    setDemoLoading(true);
    try {
      const session = await api.demoLogin();
      saveSession(session);
      setUser(session.user);
      toast.success("Signed in as Demo Manager", {
        description: "Pre-loaded with 10 Indian stores & 60 SKUs (SYNTHETIC).",
      });
      router.push("/dashboard");
    } catch {
      toast.info("Opening Dashboard preview", {
        description: "Start the backend to enable live JWT Demo Manager auth.",
      });
      router.push("/dashboard");
    } finally {
      setDemoLoading(false);
    }
  };

  return (
    <header className="sticky top-0 z-30 border-b border-border/60 bg-background/75 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
        <Link href="/" className="flex items-center gap-2.5 group">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-gradient shadow-lg shadow-violet-600/25 transition-transform group-hover:scale-105">
            <Sparkles className="h-4.5 w-4.5 text-white" />
          </div>
          <div className="flex flex-col">
            <span className="text-sm font-bold tracking-tight leading-none">
              QuickStock <span className="text-gradient">AI</span>
            </span>
            <span className="text-[10px] font-mono text-muted-foreground tracking-wider">
              SYNTHETIC DEMO
            </span>
          </div>
        </Link>

        <nav className="hidden md:flex items-center gap-1">
          {LINKS.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className={cn(
                "rounded-lg px-3 py-1.5 text-sm font-medium transition-colors",
                pathname === link.href
                  ? "bg-violet-500/15 text-violet-600 dark:text-violet-300"
                  : "text-muted-foreground hover:bg-muted/60 hover:text-foreground"
              )}
            >
              {link.label}
            </Link>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setCmdOpen(true)}
            aria-label="Open command palette"
            className="hidden sm:flex items-center gap-2 rounded-lg border border-border/80 bg-muted/40 px-2.5 py-1.5 text-xs text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
          >
            <Search className="h-3.5 w-3.5" />
            <span>Search</span>
            <kbd className="rounded bg-background/80 px-1 py-0.5 text-[10px] font-mono">Ctrl K</kbd>
          </button>

          <Button
            variant="ghost"
            size="icon"
            onClick={toggleTheme}
            aria-label="Toggle color theme"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </Button>

          <Button
            size="sm"
            onClick={handleDemo}
            disabled={demoLoading}
            className="hidden sm:inline-flex"
          >
            {demoLoading ? "Starting..." : user ? `${user.role} Mode` : "Try Live Demo"}
          </Button>

          <Button
            variant="ghost"
            size="icon"
            className="md:hidden"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label="Toggle navigation menu"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </Button>
        </div>
      </div>

      {mobileOpen && (
        <div className="border-t border-border/60 bg-background/95 backdrop-blur-xl px-4 py-3 md:hidden space-y-1">
          {LINKS.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              onClick={() => setMobileOpen(false)}
              className={cn(
                "block rounded-lg px-3 py-2 text-sm font-medium",
                pathname === link.href
                  ? "bg-violet-500/15 text-violet-500 dark:text-violet-300"
                  : "text-muted-foreground"
              )}
            >
              {link.label}
            </Link>
          ))}
          <Button className="mt-2 w-full" size="sm" onClick={handleDemo} disabled={demoLoading}>
            {demoLoading ? "Starting..." : "Continue as Demo Manager"}
          </Button>
        </div>
      )}
    </header>
  );
}
