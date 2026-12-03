"""Template-based WhyThisTurn explainer in English and Kannada (no LLM calls)."""

import json
from pathlib import Path

from .crops import CROPS
from .needscore import DEFAULT_WEIGHTS, NeedBreakdown

_KN_PATH = Path(__file__).with_name("explain_kn.json")
with _KN_PATH.open("r", encoding="utf-8") as _f:
    _KN_TEMPLATES = json.load(_f)

_EN_FACTORS: dict[str, str] = {
    "M": "soil moisture is depleted",
    "G": "crop is in a sensitive stage",
    "C": "crop water demand (ETc) is high",
    "R": "little rain is forecast in the next 48h",
    "T": "several days have passed since last watering",
}

_EN_CONFIDENCE: dict[str, str] = {
    "High": "Data confidence: High (probe reading <24h).",
    "Medium": "Data confidence: Medium (touch-the-soil <24h).",
    "Low": "Data confidence: Low (reading >24h or missing).",
}


def explain_turn(
    crop_key: str,
    breakdown: NeedBreakdown,
    nudge: float,
    weights: dict[str, float] | None = None,
) -> tuple[str, str]:
    """Return (reason_en, reason_kn) built from top two NeedScore factors, nudge, and confidence."""
    w = weights or DEFAULT_WEIGHTS
    contributions = [
        ("M", w["M"] * breakdown.m),
        ("G", w["G"] * breakdown.g),
        ("C", w["C"] * breakdown.c),
        ("R", w["R"] * breakdown.r),
        ("T", w["T"] * breakdown.t),
    ]
    contributions.sort(key=lambda item: item[1], reverse=True)
    top1, top2 = contributions[0][0], contributions[1][0]

    crop = CROPS[crop_key]
    nudge_en = (
        f" FairShare nudge (+{nudge:.2f}) applied from recent shortfall."
        if nudge >= 0.005
        else ""
    )
    reason_en = (
        f"{crop.name_en} ({breakdown.tier}): {_EN_FACTORS[top1]} and {_EN_FACTORS[top2]}."
        f"{nudge_en} {_EN_CONFIDENCE[breakdown.confidence]}"
    )

    kn_factors = _KN_TEMPLATES["factors"]
    nudge_kn = (
        _KN_TEMPLATES["nudge"].format(nudge=f"{nudge:.2f}") + " "
        if nudge >= 0.005
        else ""
    )
    reason_kn = _KN_TEMPLATES["template"].format(
        crop=crop.name_kn,
        tier=breakdown.tier,
        f1=kn_factors[top1],
        f2=kn_factors[top2],
        nudge_part=nudge_kn,
        conf_part=_KN_TEMPLATES["confidence"][breakdown.confidence],
    )
    return reason_en, reason_kn
