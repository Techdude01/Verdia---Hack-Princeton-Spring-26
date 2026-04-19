"""Compatibility wrapper for the shared K2 Think agentic scoring flow."""
from __future__ import annotations

import json
import logging
import base64
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from app.config import get_settings
from app.lib.llm import run_agent

log = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class FoodScoreResult:
    metabolic_risk_score: int
    glycemic_impact: str
    reasoning: str
    model_version: str


@dataclass
class FoodImageResult:
    item_name: str
    quantity: float
    reasoning: str
    model_version: str


def _heuristic_score(item_name: str) -> FoodScoreResult:
    """Demo-safe fallback when K2 Think is unavailable."""
    name = item_name.lower()
    high = [
        "soda",
        "coke",
        "coca-cola",
        "pepsi",
        "sprite",
        "fanta",
        "mountain dew",
        "candy",
        "cookie",
        "donut",
        "doughnut",
        "cake",
        "oreo",
        "snickers",
        "white bread",
        "bagel",
        "cereal",
        "chips",
        "dorito",
        "fries",
        "french fries",
        "ice cream",
        "pastry",
        "syrup",
        "sugar",
        "sweetened",
        "juice",
    ]
    low = [
        "salmon",
        "broccoli",
        "spinach",
        "kale",
        "avocado",
        "almond",
        "walnut",
        "olive oil",
        "egg",
        "chicken breast",
        "quinoa",
        "lentil",
        "chickpea",
        "greek yogurt",
        "blueberr",
        "strawberr",
        "tofu",
    ]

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
        "You are a clinical nutrition assistant scoring purchased foods for metabolic risk.\n"
        "Use the tavily_search tool when the product is branded, ambiguous, or needs external facts.\n"
        "Return the final answer as strict JSON only with keys: metabolic_risk_score, glycemic_impact, reasoning.\n"
        "Rules:\n"
        "- metabolic_risk_score must be an integer from 0 to 100 where higher is worse.\n"
        "- glycemic_impact must be one of: low, medium, high.\n"
        "- reasoning must be one sentence grounded in glycemic load, refined carbohydrates, added sugar, fiber, and portion size.\n"
        "- Be specific to the food and user context.\n"
        "- Do not use placeholders like 'This food is ...' or end with ellipses.\n"
        f"User context: age={age}, baseline_A1C={a1c}, existing_conditions={conditions}\n"
        f"Food: {item_name} (SKU {sku or 'n/a'}), quantity={quantity}"
    )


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


def _parse_image_response(text: str) -> FoodImageResult:
    data = _extract_first_json_object(text.strip())
    item_name = str(data.get("item_name", "")).strip()
    if not item_name:
        raise ValueError("Image scan response missing item_name")
    quantity = float(data.get("quantity", 1.0))
    if quantity <= 0:
        quantity = 1.0
    reasoning = str(data.get("reasoning", "")).strip() or "Scanned from uploaded image."
    return FoodImageResult(
        item_name=item_name[:255],
        quantity=quantity,
        reasoning=reasoning,
        model_version=settings.OLLAMA_VISION_MODEL,
    )


def _fallback_image_result(item_hint: str | None, reason: str) -> FoodImageResult:
    return FoodImageResult(
        item_name=(item_hint or "").strip() or "Meal from uploaded photo",
        quantity=1.0,
        reasoning=reason,
        model_version="heuristic-v1",
    )


def _ollama_vision_chat(prompt: str, image_bytes: bytes) -> str:
    encoded_image = base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "model": settings.OLLAMA_VISION_MODEL,
        "stream": False,
        "format": "json",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a nutrition image parser. "
                    "Return strict JSON with keys: item_name, quantity, reasoning."
                ),
            },
            {
                "role": "user",
                "content": prompt,
                "images": [encoded_image],
            },
        ],
    }
    response = httpx.post(settings.OLLAMA_API_URL, json=payload, timeout=60.0)
    response.raise_for_status()
    data = response.json()
    content = str((data.get("message") or {}).get("content", "")).strip()
    if not content:
        raise ValueError("Empty response content from Ollama vision model")
    return content


def scan_food_image(
    image_bytes: bytes,
    mime_type: str,
    profile: Optional[dict[str, Any]] = None,
    item_hint: Optional[str] = None,
) -> FoodImageResult:
    profile = profile or {}
    hint = (item_hint or "").strip()
    age = profile.get("age", 45)
    a1c = profile.get("baseline_A1C", 5.9)
    conditions = ", ".join(profile.get("conditions", []) or ["none"])
    prompt = (
        "Identify the primary food or drink in this image and estimate quantity.\n"
        "Return strict JSON only with keys: item_name, quantity, reasoning.\n"
        "Rules:\n"
        "- item_name: concise, specific food name under 80 chars.\n"
        "- quantity: numeric estimate in servings, default 1.0 if uncertain.\n"
        "- reasoning: one sentence about visible cues.\n"
        f"- image_mime_type: {mime_type}\n"
        f"- user_context: age={age}, baseline_A1C={a1c}, existing_conditions={conditions}\n"
    )
    if hint:
        prompt += f"- optional_user_hint: {hint}\n"

    try:
        text = _ollama_vision_chat(prompt, image_bytes)
        parsed = _parse_image_response(text)
        parsed.model_version = settings.OLLAMA_VISION_MODEL
        return parsed
    except Exception as exc:
        log.exception("Ollama vision scan failed; using fallback label: %s", exc)
        return _fallback_image_result(
            hint,
            "Image parsing failed locally; using hint/generic label so scoring can continue.",
        )


def _validated_score_result(result: FoodScoreResult) -> FoodScoreResult:
    if _reasoning_is_incomplete(result.reasoning):
        raise ValueError(f"Incomplete reasoning from K2 Think: {result.reasoning!r}")
    return result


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

    base_prompt = _prompt(item_name=item_name, sku=sku, quantity=quantity, profile=profile)

    try:
        for retry in (False, True):
            prompt = base_prompt
            if retry:
                prompt += (
                    "\n\nThe previous final answer was invalid or incomplete. "
                    "Return strict JSON with one complete reasoning sentence and no ellipses."
                )

            try:
                agent_result = run_agent(prompt, max_iterations=5)
                if not agent_result.final_answer:
                    raise ValueError("Empty final answer from K2 Think agent")
                return _validated_score_result(_parse_score_response(agent_result.final_answer))
            except Exception as exc:
                if not retry:
                    log.warning("Retrying K2 Think scoring after invalid response for '%s': %s", item_name, exc)
                    continue
                raise
    except Exception as exc:
        log.exception("K2 Think scoring failed; falling back to heuristic: %s", exc)
        return _heuristic_score(item_name)
