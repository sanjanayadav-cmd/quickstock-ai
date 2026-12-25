"""SHAP-to-plain-English explainability engine for QuickStock AI.

Turns tree-model SHAP contributions into clear, jargon-free sentences that a
kirana shopkeeper can trust in seconds — shared by the API, UI waterfall chart,
and (in Milestone 4) the Kirana Copilot.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import shap

from ml.features import FEATURE_COLUMNS, FEATURE_LABELS


def format_contribution_text(
    feature: str,
    value: float,
    shap_value: float,
    context: dict[str, Any] | None = None,
) -> str:
    """Convert a single (feature, raw_value, shap_value) triple into plain English."""
    ctx = context or {}
    item_name = ctx.get("item_name", "this item")
    category = str(ctx.get("category", "")).replace("_", " ")
    fest_name = ctx.get("festival_name") or "an upcoming festival"

    sign = "+" if shap_value >= 0 else ""
    amt = f"{sign}{shap_value:.2f} units"
    direction_word = "lifts" if shap_value >= 0 else "lowers"

    if feature == "festival_category_lift":
        pct = (value - 1.0) * 100.0
        if abs(pct) < 2.0:
            return f"No major festival shift for {category} ({amt})."
        if pct > 0:
            return f"{fest_name} typically boosts {category} by about +{pct:.0f}%, pushing demand {amt}."
        return f"{fest_name} typically dips {category} by {pct:.0f}%, pulling demand {amt}."

    if feature in {"is_festival", "festival_intensity"}:
        if value > 0:
            return f"{fest_name} window is active, which {direction_word} expected sales ({amt})."
        return f"Non-festival day keeps demand closer to routine levels ({amt})."

    if feature in {"is_rain", "rain_mm"}:
        if value >= 0.5:
            if shap_value >= 0:
                return f"Rain ({value:.1f} mm) drives more stay-at-home orders for {item_name} ({amt})."
            return f"Rain ({value:.1f} mm) cools footfall and appetite for {item_name} ({amt})."
        return f"Dry weather keeps normal walk-in demand ({amt})."

    if feature == "temperature_c":
        if shap_value >= 0:
            return f"Temperature around {value:.0f}°C supports higher demand for {item_name} ({amt})."
        return f"Temperature around {value:.0f}°C slightly dampens demand for {item_name} ({amt})."

    if feature == "is_promo":
        if value >= 0.5:
            return f"Active promotion discount attracts extra buyers ({amt})."
        return f"No discount running today ({amt})."

    if feature == "is_salary_day":
        if value >= 0.5:
            return f"Salary-week dates (1st–5th / month-end) lift household basket sizes ({amt})."
        return f"Mid-month dates see normal spending ({amt})."

    if feature == "is_weekend":
        if value >= 0.5:
            return f"Weekend shopping traffic boosts {item_name} ({amt})."
        return f"Weekday pace is calmer than weekends ({amt})."

    if feature in {"hour", "hour_sin", "hour_cos"}:
        hr = int(ctx.get("hour", round(value)))
        label_hr = f"{hr:02d}:00"
        if shap_value >= 0:
            return f"{label_hr} is a peak shopping hour for {item_name} ({amt})."
        return f"{label_hr} is a quieter hour for {item_name} ({amt})."

    if feature == "lag_168":
        return f"Same hour last week sold {value:.1f} units, anchoring this forecast ({amt})."

    if feature == "lag_24":
        return f"Yesterday at this hour sold {value:.1f} units ({amt})."

    if feature == "lag_1":
        return f"Last hour moved {value:.1f} units, showing current momentum ({amt})."

    if feature == "rolling_mean_24":
        return f"Recent 24-hour average is {value:.2f} units/hr ({amt})."

    if feature == "rolling_mean_168":
        return f"7-day baseline pace is {value:.2f} units/hr ({amt})."

    if feature == "is_dark_store":
        if value >= 0.5:
            return f"24/7 dark-store format captures extra instant-delivery demand ({amt})."
        return f"Neighborhood kirana operating hours set the baseline ({amt})."

    label = FEATURE_LABELS.get(feature, feature.replace("_", " "))
    return f"{label} {direction_word} the forecast ({amt})."


def build_plain_english_explanation(
    feature_names: list[str],
    feature_values: np.ndarray,
    shap_values: np.ndarray,
    base_value: float,
    predicted_value: float,
    context: dict[str, Any] | None = None,
    top_k: int = 6,
) -> dict[str, Any]:
    """Aggregate SHAP values into structured contributions and concise shopkeeper copy."""
    ctx = context or {}
    item_name = ctx.get("item_name", "this item")
    vals = np.asarray(feature_values, dtype=np.float64).ravel()
    shaps = np.asarray(shap_values, dtype=np.float64).ravel()

    # Merge cyclical pairs (hour_sin+hour_cos, dow_sin+dow_cos) so reasons never repeat
    merged: dict[str, dict[str, float]] = {}
    for name, val, sv in zip(feature_names, vals, shaps):
        if name in {"hour_sin", "hour_cos"}:
            key = "hour"
            display_val = float(ctx.get("hour", vals[feature_names.index("hour")] if "hour" in feature_names else 12))
        elif name in {"dow_sin", "dow_cos"}:
            key = "day_of_week"
            display_val = float(vals[feature_names.index("day_of_week")] if "day_of_week" in feature_names else 0)
        else:
            key = name
            display_val = float(val)

        if key not in merged:
            merged[key] = {"value": display_val, "shap": float(sv)}
        else:
            merged[key]["shap"] += float(sv)

    ranked = sorted(merged.items(), key=lambda kv: abs(kv[1]["shap"]), reverse=True)
    contributions: list[dict[str, Any]] = []
    for key, data in ranked[:top_k]:
        sv = round(data["shap"], 4)
        dv = round(data["value"], 3)
        direction = "up" if sv > 0.02 else ("down" if sv < -0.02 else "neutral")
        contributions.append(
            {
                "feature": key,
                "label": FEATURE_LABELS.get(key, key.replace("_", " ").title()),
                "value": dv,
                "shap_value": sv,
                "direction": direction,
                "plain_text": format_contribution_text(key, dv, sv, context=ctx),
            }
        )

    reasons = [c["plain_text"] for c in contributions[:4] if abs(c["shap_value"]) >= 0.03]
    if not reasons and contributions:
        reasons = [contributions[0]["plain_text"]]

    # Concise headline summary
    delta = predicted_value - base_value
    top_driver = contributions[0] if contributions else None
    if top_driver and abs(top_driver["shap_value"]) >= 0.15:
        verb = "higher" if delta >= 0 else "lower"
        summary = (
            f"Expected demand for {item_name} is {predicted_value:.1f} units/hr "
            f"({verb} than the {base_value:.1f} baseline), mainly driven by "
            f"{top_driver['label'].lower()} ({top_driver['shap_value']:+.2f} units)."
        )
    else:
        summary = (
            f"Expected demand for {item_name} is steady at {predicted_value:.1f} units/hr, "
            f"right around the {base_value:.1f} baseline."
        )

    return {
        "baseline_value": round(float(base_value), 3),
        "predicted_value": round(max(float(predicted_value), 0.0), 3),
        "summary": summary,
        "reasons": reasons,
        "contributions": contributions,
    }


class ShapExplainerService:
    """Thin lazy wrapper around shap.TreeExplainer for fast per-prediction explanations."""

    def __init__(self, xgb_model: Any) -> None:
        self._model = xgb_model
        self._explainer: shap.TreeExplainer | None = None

    def _get_explainer(self) -> shap.TreeExplainer:
        if self._explainer is None:
            self._explainer = shap.TreeExplainer(self._model)
        return self._explainer

    def explain_row(
        self,
        feature_row: np.ndarray,
        predicted_value: float,
        context: dict[str, Any] | None = None,
        top_k: int = 8,
    ) -> dict[str, Any]:
        explainer = self._get_explainer()
        x_2d = np.asarray(feature_row, dtype=np.float32).reshape(1, -1)
        sv = explainer.shap_values(x_2d)
        shap_arr = np.asarray(sv).reshape(-1)
        expected = explainer.expected_value
        base_val = float(np.asarray(expected).reshape(-1)[0])
        return build_plain_english_explanation(
            feature_names=FEATURE_COLUMNS,
            feature_values=x_2d.ravel(),
            shap_values=shap_arr,
            base_value=base_val,
            predicted_value=predicted_value,
            context=context,
            top_k=top_k,
        )
