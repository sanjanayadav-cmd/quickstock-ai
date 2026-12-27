"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { Toaster } from "sonner";
import { CommandPalette } from "./command-palette";
import { KiranaCopilotPanel } from "./kirana-copilot";
import { ServerWakeupBanner } from "./server-wakeup";
import { getStoredUser, type AuthSession } from "@/lib/api";

interface AppContextValue {
  theme: "dark" | "light";
  toggleTheme: () => void;
  selectedStore: string;
  setSelectedStore: (id: string) => void;
  cmdOpen: boolean;
  setCmdOpen: (open: boolean) => void;
  user: AuthSession["user"] | null;
  setUser: (u: AuthSession["user"] | null) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside Providers");
  return ctx;
}

export function Providers({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [selectedStore, setSelectedStore] = useState<string>("STR01");
  const [cmdOpen, setCmdOpen] = useState(false);
  const [user, setUser] = useState<AuthSession["user"] | null>(null);

  useEffect(() => {
    const savedTheme = window.localStorage.getItem("qs_theme");
    const initial = savedTheme === "light" ? "light" : "dark";
    setTheme(initial);
    document.documentElement.classList.toggle("dark", initial === "dark");
    setUser(getStoredUser());
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.classList.toggle("dark", next === "dark");
    window.localStorage.setItem("qs_theme", next);
  };

  return (
    <AppContext.Provider
      value={{ theme, toggleTheme, selectedStore, setSelectedStore, cmdOpen, setCmdOpen, user, setUser }}
    >
      {children}
      <ServerWakeupBanner />
      <KiranaCopilotPanel />
      <CommandPalette />
      <Toaster theme={theme} position="bottom-right" richColors />
    </AppContext.Provider>
  );
}
