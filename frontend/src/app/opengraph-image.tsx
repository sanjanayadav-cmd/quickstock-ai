import { ImageResponse } from "next/og";
import { REAL_BACKTEST, REAL_METRICS, WAPE_REDUCTION_PCT } from "@/data/realMetrics";

export const runtime = "edge";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          height: "100%",
          width: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: "64px",
          background: "linear-gradient(135deg, #070a18 0%, #111633 50%, #091d2b 100%)",
          color: "#f8fafc",
          fontFamily: "sans-serif",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "16px" }}>
          <div
            style={{
              width: "52px",
              height: "52px",
              borderRadius: "14px",
              background: "linear-gradient(135deg, #7c3aed, #06b6d4)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: "28px",
              fontWeight: 800,
            }}
          >
            Q
          </div>
          <span style={{ fontSize: "30px", fontWeight: 700 }}>QuickStock AI</span>
          <span
            style={{
              marginLeft: "auto",
              padding: "8px 16px",
              borderRadius: "999px",
              border: "1px solid rgba(251, 191, 36, 0.45)",
              color: "#fcd34d",
              fontSize: "16px",
            }}
          >
            SYNTHETIC DATA DEMO
          </span>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
          <div style={{ fontSize: "58px", fontWeight: 800, lineHeight: 1.08 }}>
            Know what to stock tomorrow — with a range and a reason.
          </div>
          <div style={{ fontSize: "24px", color: "#94a3b8" }}>
            Explainable XGBoost quantile forecasting for Indian kirana &amp; dark stores.
          </div>
        </div>

        <div style={{ display: "flex", gap: "28px" }}>
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              padding: "20px 28px",
              borderRadius: "18px",
              background: "rgba(124, 58, 237, 0.16)",
              border: "1px solid rgba(124, 58, 237, 0.35)",
            }}
          >
            <span style={{ fontSize: "38px", fontWeight: 800, color: "#c4b5fd" }}>
              -{WAPE_REDUCTION_PCT}%
            </span>
            <span style={{ fontSize: "16px", color: "#cbd5e1" }}>
              WAPE vs Naive ({REAL_METRICS.overall.xgboost_point.wape_pct}%)
            </span>
          </div>
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              padding: "20px 28px",
              borderRadius: "18px",
              background: "rgba(6, 182, 212, 0.16)",
              border: "1px solid rgba(6, 182, 212, 0.35)",
            }}
          >
            <span style={{ fontSize: "38px", fontWeight: 800, color: "#67e8f9" }}>
              {REAL_BACKTEST.overall.money_saved_pct}%
            </span>
            <span style={{ fontSize: "16px", color: "#cbd5e1" }}>
              Cost saved vs Gut Rule
            </span>
          </div>
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              padding: "20px 28px",
              borderRadius: "18px",
              background: "rgba(16, 185, 129, 0.14)",
              border: "1px solid rgba(16, 185, 129, 0.35)",
            }}
          >
            <span style={{ fontSize: "38px", fontWeight: 800, color: "#6ee7b7" }}>
              {REAL_METRICS.quantile_calibration.coverage_all_pct}%
            </span>
            <span style={{ fontSize: "16px", color: "#cbd5e1" }}>
              P10–P90 Band Coverage
            </span>
          </div>
        </div>
      </div>
    ),
    { ...size }
  );
}
