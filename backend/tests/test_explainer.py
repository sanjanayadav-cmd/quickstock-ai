"""Unit tests for SHAP-to-plain-English explanation logic."""

from __future__ import annotations

import numpy as np

from app.services.explainer import build_plain_english_explanation, format_contribution_text
from ml.features import FEATURE_COLUMNS


def test_format_contribution_festival_lift_positive_and_negative() -> None:
    pos = format_contribution_text(
        "festival_category_lift",
        value=1.85,
        shap_value=2.34,
        context={"item_name": "Kaju Katli Box 250g", "category": "sweets", "festival_name": "Diwali"},
    )
    assert "Diwali" in pos
    assert "+85%" in pos
    assert "+2.34 units" in pos

    neg = format_contribution_text(
        "festival_category_lift",
        value=0.78,
        shap_value=-0.85,
        context={"item_name": "Masala Noodles 70g", "category": "instant_food", "festival_name": "Diwali"},
    )
    assert "Diwali" in neg
    assert "-22%" in neg
    assert "-0.85 units" in neg


def test_format_contribution_rain_direction() -> None:
    up = format_contribution_text("rain_mm", 8.5, 1.2, {"item_name": "Masala Noodles 70g"})
    down = format_contribution_text("rain_mm", 8.5, -0.9, {"item_name": "Choco Cone 120ml"})
    assert "8.5 mm" in up and "more stay-at-home" in up
    assert "8.5 mm" in down and "cools footfall" in down


def test_build_plain_english_explanation_merges_cyclical_and_ranks() -> None:
    vals = np.zeros(len(FEATURE_COLUMNS), dtype=np.float32)
    shaps = np.zeros(len(FEATURE_COLUMNS), dtype=np.float32)

    vals[FEATURE_COLUMNS.index("festival_category_lift")] = 1.85
    shaps[FEATURE_COLUMNS.index("festival_category_lift")] = 2.6

    vals[FEATURE_COLUMNS.index("hour")] = 19.0
    shaps[FEATURE_COLUMNS.index("hour_sin")] = -0.8
    shaps[FEATURE_COLUMNS.index("hour_cos")] = -0.3

    vals[FEATURE_COLUMNS.index("is_promo")] = 1.0
    shaps[FEATURE_COLUMNS.index("is_promo")] = 0.7

    result = build_plain_english_explanation(
        feature_names=FEATURE_COLUMNS,
        feature_values=vals,
        shap_values=shaps,
        base_value=2.0,
        predicted_value=4.2,
        context={"item_name": "Kaju Katli Box 250g", "category": "sweets", "festival_name": "Diwali", "hour": 19},
        top_k=5,
    )

    assert result["contributions"][0]["feature"] == "festival_category_lift"
    assert result["contributions"][0]["direction"] == "up"
    # Cyclical sin/cos merged into single "hour" entry
    hour_entries = [c for c in result["contributions"] if c["feature"] == "hour"]
    assert len(hour_entries) == 1
    assert np.isclose(hour_entries[0]["shap_value"], -1.1, atol=1e-3)
    assert "Kaju Katli" in result["summary"]
    assert len(result["reasons"]) >= 2
