"""K2 Think-powered per-food metabolic risk scoring.

This module keeps the historical filename so the rest of the app can keep
importing it unchanged, but the live provider is K2 Think V2 via its
OpenAI-compatible chat completions API.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class FoodScoreResult:
    metabolic_risk_score: int
    glycemic_impact: str
    reasoning: str
    model_version: str


def _heuristic_score(item_name: str) -> FoodScoreResult:
    """Demo-safe fallback when K2 Think is unavailable."""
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
                reasoning=f"{item_name} is high in refined carbohydrates and added sugar, driving rapid glucose and insulin spikes.",
                model_version="heuristic-v1",
            )
    for k in low:
        if k in name:
            return FoodScoreResult(
                metabolic_risk_score=18,
                glycemic_impact="low",
                reasoning=f"{item_name} is nutrient-dense with low glycemic load and supports more stable blood glucose.",
                model_version="heuristic-v1",
            )
    return FoodScoreResult(
        metabolic_risk_score=50,
        glycemic_impact="medium",
        reasoning=f"{item_name} has a moderate expected impact on blood glucose; portion size and preparation matter.",
        model_version="heuristic-v1",
    )


def _prompt(item_name: str, sku: Optional[str], quantity: float, profile: dict[str, Any]) -> str:
    age = profile.get("age", 45)
    a1c = profile.get("baseline_A1C", 5.9)
    conditions = ", ".join(profile.get("conditions", []) or ["none"])
    return (
        "You are a clinical nutrition assistant.\n"
        "Return JSON only with keys: metabolic_risk_score, glycemic_impact, reasoning.\n"
        "Rules:\n"
        "- metabolic_risk_score must be an integer from 0 to 100 where higher is worse.\n"
        "- glycemic_impact must be one of: low, medium, high.\n"
        "- reasoning must be one sentence grounded in glycemic load, refined carbohydrates, added sugar, fiber, and portion size.\n"
        "- Be specific to the food and user context.\n\n"
        "- Do not use placeholders like 'This food is ...' or end with ellipses.\n"
        f"User context: age={age}, baseline_A1C={a1c}, existing_conditions={conditions}\n"
        f"Food: {item_name} (SKU {sku or 'n/a'}), quantity={quantity}"
    )


def _extract_stream_text(event: dict[str, Any]) -> str:
    choices = event.get("choices") or []
    if not choices:
        return ""
    delta = choices[0].get("delta") or {}
    content = delta.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return ""


def _read_streamed_completion(payload: dict[str, Any]) -> str:
    headers = {
        "Authorization": f"Bearer {settings.K2THINK_API_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    chunks: list[str] = []
    with httpx.stream(
        "POST",
        settings.K2THINK_API_URL,
        headers=headers,
        json=payload,
        timeout=45.0,
    ) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines():
            if not line:
                continue
            line = line.strip()
            if line.startswith("data:"):
                line = line[5:].strip()
            if not line or line == "[DONE]":
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = _extract_stream_text(event)
            if text:
                chunks.append(text)
    return "".join(chunks).strip()


def _extract_first_json_object(text: str) -> dict[str, Any]:
    decoder = json.JSONDecoder()
    for idx, char in enumerate(text):
        if char != "{":
            continue
        try:
            data, _end = decoder.raw_decode(text[idx:])
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            continue
    raise json.JSONDecodeError("No JSON object found", text, 0)


def _parse_score_response(text: str) -> FoodScoreResult:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    data = _extract_first_json_object(cleaned)
    score = int(data["metabolic_risk_score"])
    score = max(0, min(100, score))
    impact = str(data.get("glycemic_impact", "medium")).lower()
    if impact not in ("low", "medium", "high"):
        impact = "medium"
    reasoning = str(data.get("reasoning", "")).strip() or "No reasoning provided."
    return FoodScoreResult(
        metabolic_risk_score=score,
        glycemic_impact=impact,
        reasoning=reasoning,
        model_version=settings.K2THINK_MODEL,
    )


def _reasoning_is_incomplete(reasoning: str) -> bool:
    cleaned = reasoning.strip()
    lowered = cleaned.lower()
    return (
        len(cleaned) < 24
        or cleaned.endswith("...")
        or "this food is ..." in lowered
        or lowered in {"this food is", "no reasoning provided."}
    )


def _validated_score_result(result: FoodScoreResult) -> FoodScoreResult:
    if _reasoning_is_incomplete(result.reasoning):
        raise ValueError(f"Incomplete reasoning from K2 Think: {result.reasoning!r}")
    return result


def _messages(
    *,
    item_name: str,
    sku: Optional[str],
    quantity: float,
    profile: dict[str, Any],
    retry: bool,
) -> list[dict[str, str]]:
    messages = [
        {
            "role": "system",
            "content": "You are a clinical nutrition scoring engine that must respond with strict JSON only.",
        },
        {
            "role": "user",
            "content": _prompt(item_name=item_name, sku=sku, quantity=quantity, profile=profile),
        },
    ]
    if retry:
        messages.append(
            {
                "role": "user",
                "content": (
                    "Your previous answer was incomplete or used placeholder wording. "
                    "Regenerate the JSON with one complete reasoning sentence and no ellipses."
                ),
            }
        )
    return messages


def score_food(
    item_name: str,
    sku: Optional[str] = None,
    quantity: float = 1.0,
    profile: Optional[dict] = None,
) -> FoodScoreResult:
    profile = profile or {}

    if not settings.K2THINK_API_KEY:
        log.warning("K2THINK_API_KEY not set; using heuristic scorer for '%s'", item_name)
        return _heuristic_score(item_name)

    try:
        for retry in (False, True):
            payload = {
                "model": settings.K2THINK_MODEL,
                "stream": True,
                "temperature": 0.2,
                "messages": _messages(
                    item_name=item_name,
                    sku=sku,
                    quantity=quantity,
                    profile=profile,
                    retry=retry,
                ),
            }
            try:
                streamed_text = _read_streamed_completion(payload)
                if not streamed_text:
                    raise ValueError("Empty streamed response from K2 Think")
                return _validated_score_result(_parse_score_response(streamed_text))
            except Exception as e:
                if not retry:
                    log.warning("Retrying K2 Think scoring after invalid response for '%s': %s", item_name, e)
                    continue
                raise
    except Exception as e:
        log.exception("K2 Think scoring failed; falling back to heuristic: %s", e)
        return _heuristic_score(item_name)
