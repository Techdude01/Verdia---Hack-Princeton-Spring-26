"""Gemini-powered per-food metabolic risk scoring.

Input:  an item_name, optional SKU, quantity, and user metabolic profile.
Output: a calibrated risk score (0-100), glycemic_impact bucket, and a
one-sentence reasoning grounded in glycemic load / refined carbs / fiber.

Uses Gemini structured JSON output with a response schema so we never need to
parse free-text. Falls back to a deterministic heuristic when no API key is
present so the demo still runs without network access.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Optional

from app.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()

_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "metabolic_risk_score": {"type": "integer"},
        "glycemic_impact": {"type": "string", "enum": ["low", "medium", "high"]},
        "reasoning": {"type": "string"},
    },
    "required": ["metabolic_risk_score", "glycemic_impact", "reasoning"],
}


@dataclass
class FoodScoreResult:
    metabolic_risk_score: int
    glycemic_impact: str
    reasoning: str
    model_version: str


def _heuristic_score(item_name: str) -> FoodScoreResult:
    """Demo-safe fallback when GEMINI_API_KEY is unset.

    Keyword-matches common high/low glycemic items so the demo works offline.
    """
    name = item_name.lower()
    high = ["soda", "coke", "coca-cola", "pepsi", "sprite", "fanta", "mountain dew",
            "candy", "cookie", "donut", "doughnut", "cake", "oreo", "snickers",
            "white bread", "bagel", "cereal", "chips", "dorito", "fries", "french fries",
            "ice cream", "pastry", "syrup", "sugar", "sweetened", "juice"]
    low = ["salmon", "broccoli", "spinach", "kale", "avocado", "almond", "walnut",
           "olive oil", "egg", "chicken breast", "quinoa", "lentil", "chickpea",
           "greek yogurt", "blueberr", "strawberr", "tofu"]

    for k in high:
        if k in name:
            return FoodScoreResult(
                metabolic_risk_score=82,
                glycemic_impact="high",
                reasoning=f"{item_name} is high in refined carbohydrates and added sugar, driving rapid glucose/insulin spikes.",
                model_version="heuristic-v1",
            )
    for k in low:
        if k in name:
            return FoodScoreResult(
                metabolic_risk_score=18,
                glycemic_impact="low",
                reasoning=f"{item_name} is nutrient-dense with low glycemic load and supports stable blood glucose.",
                model_version="heuristic-v1",
            )
    return FoodScoreResult(
        metabolic_risk_score=50,
        glycemic_impact="medium",
        reasoning=f"{item_name} has a moderate expected impact on blood glucose; context and portion matter.",
        model_version="heuristic-v1",
    )


def score_food(
    item_name: str,
    sku: Optional[str] = None,
    quantity: float = 1.0,
    profile: Optional[dict] = None,
) -> FoodScoreResult:
    profile = profile or {}
    age = profile.get("age", 45)
    a1c = profile.get("baseline_A1C", 5.9)
    conditions = ", ".join(profile.get("conditions", []) or ["none"])

    if not settings.GEMINI_API_KEY:
        log.warning("GEMINI_API_KEY not set; using heuristic scorer for '%s'", item_name)
        return _heuristic_score(item_name)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        prompt = (
            "You are a clinical nutrition assistant. Given a food item, return a "
            "metabolic_risk_score (0-100, higher = worse for metabolic health), a "
            "glycemic_impact (low/medium/high), and a one-sentence reasoning "
            "grounded in glycemic load, refined-carb content, added sugar, and "
            "fiber. Be specific and reference the food.\n\n"
            f"User context: age={age}, baseline_A1C={a1c}, existing_conditions={conditions}\n"
            f"Food: {item_name} (SKU {sku or 'n/a'}), quantity={quantity}"
        )
        resp = client.models.generate_content(
            model=settings.GEMINI_MODEL_SCORING,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=_RESPONSE_SCHEMA,
                temperature=0.2,
            ),
        )
        data = json.loads(resp.text)
        score = int(data["metabolic_risk_score"])
        score = max(0, min(100, score))
        impact = data["glycemic_impact"]
        if impact not in ("low", "medium", "high"):
            impact = "medium"
        return FoodScoreResult(
            metabolic_risk_score=score,
            glycemic_impact=impact,
            reasoning=data["reasoning"],
            model_version=settings.GEMINI_MODEL_SCORING,
        )
    except Exception as e:
        log.exception("Gemini scoring failed; falling back to heuristic: %s", e)
        return _heuristic_score(item_name)
