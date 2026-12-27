import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { Providers } from "@/components/providers";
import { Navbar } from "@/components/navbar";
import { Footer } from "@/components/footer";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
});

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL || "https://quickstock-ai.vercel.app";

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: {
    default: "QuickStock AI — Explainable Demand Forecasting for Indian Retailers",
    template: "%s | QuickStock AI",
  },
  description:
    "Big companies have forecasting teams. Small shops have nothing. QuickStock AI tells a shopkeeper what to stock tomorrow with P10–P90 ranges, plain-English SHAP reasons, and a multilingual copilot.",
  openGraph: {
    type: "website",
    title: "QuickStock AI — Smart Inventory for Kirana & Dark Stores",
    description:
      "Explainable XGBoost quantile forecasting, Newsvendor restock ranking, 1,000-run Monte Carlo risk, and Gut vs AI backtesting. Demo uses labeled SYNTHETIC data.",
    siteName: "QuickStock AI",
    url: SITE_URL,
  },
  twitter: {
    card: "summary_large_image",
    title: "QuickStock AI — Explainable Demand Forecasting",
    description:
      "Range forecasts (P10–P90), plain-English SHAP reasons, and smart restock plans for Indian retail.",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className={`${inter.variable} ${jetbrainsMono.variable} font-sans min-h-screen flex flex-col`}>
        {/* Subtle animated grid + radial violet/cyan glow background */}
        <div className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
          <div className="absolute inset-0 bg-grid opacity-55 dark:opacity-70" />
          <div className="absolute -top-40 left-1/4 h-[520px] w-[520px] rounded-full bg-violet-600/20 blur-[120px] animate-pulse-slow" />
          <div className="absolute top-1/3 -right-32 h-[460px] w-[460px] rounded-full bg-cyan-500/15 blur-[120px] animate-pulse-slow" />
          <div className="absolute bottom-0 left-1/3 h-[380px] w-[380px] rounded-full bg-indigo-600/15 blur-[120px]" />
        </div>

        <Providers>
          <Navbar />
          <main className="flex-1">{children}</main>
          <Footer />
        </Providers>
      </body>
    </html>
  );
}
