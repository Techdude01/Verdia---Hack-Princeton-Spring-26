"""Compatibility wrapper for the shared K2 Think agentic scoring flow."""
from __future__ import annotations

import asyncio
import base64
import json
import logging
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Optional

import httpx
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.config import get_settings
from app.lib.llm import run_agent

log = logging.getLogger(__name__)
settings = get_settings()


class NotFoodError(ValueError):
    """Raised when the item is not a food or drink."""


@dataclass
class FoodScoreResult:
    metabolic_risk_score: int
    glycemic_impact: str
    reasoning: str
    model_version: str


@dataclass
class FoodImageItemResult:
    name: str
    quantity: float
    serving_unit: str | None


@dataclass
class FoodImageResult:
    item_name: str
    quantity: float
    reasoning: str
    model_version: str
    is_food: bool
    confidence: float
    items: list[FoodImageItemResult]
    serving_unit: str | None
    notes: str | None


class _VisionItemSchema(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    quantity: float = 1.0
    serving_unit: str | None = None

    @field_validator("quantity")
    @classmethod
    def _quantity_must_be_positive(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("quantity must be > 0")
        return value


class _VisionPayloadSchema(BaseModel):
    is_food: bool
    confidence: float = Field(ge=0.0, le=1.0)
    items: list[_VisionItemSchema] = Field(min_length=1)
    serving_unit: str | None = None
    notes: str | None = None


_NON_FOOD_KEYWORDS = [
    "chair", "table", "desk", "sofa", "couch", "lamp", "shelf", "cabinet",
    "keyboard", "mouse", "monitor", "laptop", "phone", "charger", "cable",
    "shirt", "pants", "shoes", "jacket", "sock", "hat", "glove",
    "book", "pen", "pencil", "notebook", "folder", "stapler",
    "shampoo", "soap", "toothpaste", "deodorant", "lotion", "razor",
    "toy", "game", "lego", "puzzle", "doll",
    "battery", "bulb", "outlet", "switch", "remote",
]


def _heuristic_score(item_name: str) -> FoodScoreResult:
    """Demo-safe fallback when K2 Think is unavailable."""
    name = item_name.lower()
    if any(kw in name for kw in _NON_FOOD_KEYWORDS):
        raise NotFoodError(f"'{item_name}' does not appear to be a food or drink.")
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
        "IMPORTANT: If the item is NOT a food or drink (e.g. furniture, electronics, clothing, toiletries), "
        "return ONLY: {\"not_food\": true, \"reasoning\": \"<one sentence why it is not a food or drink>\"}\n"
        "Otherwise return strict JSON with keys: metabolic_risk_score, glycemic_impact, reasoning.\n"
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
    if data.get("not_food"):
        raise NotFoodError(data.get("reasoning", "Item is not a food or drink."))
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


def normalize_image_for_vision(image_bytes: bytes) -> tuple[bytes, str]:
    try:
        with Image.open(BytesIO(image_bytes)) as image:
            normalized = ImageOps.exif_transpose(image)
            if normalized.mode != "RGB":
                normalized = normalized.convert("RGB")
            normalized.thumbnail((1024, 1024))
            out = BytesIO()
            normalized.save(out, format="JPEG", quality=85, optimize=True)
    except UnidentifiedImageError as exc:
        raise ValueError("Unsupported image format") from exc
    return out.getvalue(), "image/jpeg"


def _parse_image_response(text: str) -> FoodImageResult:
    raw = _extract_first_json_object(text.strip())
    try:
        payload = _VisionPayloadSchema.model_validate(raw)
    except ValidationError as exc:
        raise ValueError(f"Invalid vision response shape: {exc}") from exc

    first = payload.items[0]
    notes = payload.notes.strip() if payload.notes else None
    reasoning = notes or "Vision parser returned no additional notes."
    return FoodImageResult(
        item_name=first.name[:255],
        quantity=first.quantity,
        reasoning=reasoning,
        model_version=settings.OLLAMA_VISION_MODEL,
        is_food=payload.is_food,
        confidence=payload.confidence,
        items=[
            FoodImageItemResult(
                name=item.name[:255],
                quantity=item.quantity,
                serving_unit=item.serving_unit,
            )
            for item in payload.items
        ],
        serving_unit=payload.serving_unit,
        notes=notes,
    )


def _fallback_image_result(item_hint: str | None, reason: str) -> FoodImageResult:
    fallback_name = (item_hint or "").strip() or "Meal from uploaded photo"
    return FoodImageResult(
        item_name=fallback_name,
        quantity=1.0,
        reasoning=reason,
        model_version="heuristic-v1",
        is_food=True,
        confidence=0.0,
        items=[FoodImageItemResult(name=fallback_name, quantity=1.0, serving_unit="serving")],
        serving_unit="serving",
        notes=reason,
    )


async def _ollama_vision_chat(prompt: str, image_bytes: bytes) -> str:
    encoded_image = base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "model": settings.OLLAMA_VISION_MODEL,
        "stream": False,
        "format": "json",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a nutrition image parser.\n"
                    "Return strict JSON with keys: is_food, confidence, items, serving_unit, notes.\n"
                    "items must be an array of objects with keys: name, quantity, serving_unit."
                ),
            },
            {
                "role": "user",
                "content": prompt,
                "images": [encoded_image],
            },
        ],
    }
    timeout_s = max(1.0, float(settings.OLLAMA_VISION_TIMEOUT_SECONDS))
    max_retries = max(1, int(settings.OLLAMA_VISION_MAX_RETRIES))
    timeout = httpx.Timeout(timeout_s, connect=min(3.0, timeout_s))

    async with httpx.AsyncClient(timeout=timeout) as client:
        for attempt in range(max_retries):
            try:
                response = await client.post(settings.OLLAMA_API_URL, json=payload)
                response.raise_for_status()
                data = response.json()
                content = str((data.get("message") or {}).get("content", "")).strip()
                if not content:
                    raise ValueError("Empty response content from Ollama vision model")
                return content
            except (httpx.HTTPError, ValueError) as exc:
                if attempt == max_retries - 1:
                    raise
                backoff = 0.35 * (2**attempt)
                log.warning("Retrying Ollama vision call after error (%s/%s): %s", attempt + 1, max_retries, exc)
                await asyncio.sleep(backoff)
    raise RuntimeError("Unreachable vision retry state")


async def scan_food_image(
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
        "Identify whether the image contains food or drink and extract meal details.\n"
        "Return strict JSON only with this shape:\n"
        "{\n"
        '  "is_food": boolean,\n'
        '  "confidence": number (0.0 to 1.0),\n'
        '  "items": [{"name": string, "quantity": number, "serving_unit": string|null}],\n'
        '  "serving_unit": string|null,\n'
        '  "notes": string|null\n'
        "}\n"
        "Rules:\n"
        "- confidence reflects visual certainty.\n"
        "- if uncertain, keep confidence low and use conservative names.\n"
        "- item name should be concise and specific.\n"
        "- quantity must be in servings and > 0.\n"
        f"- image_mime_type: {mime_type}\n"
        f"- user_context: age={age}, baseline_A1C={a1c}, existing_conditions={conditions}\n"
    )
    if hint:
        prompt += f"- optional_user_hint: {hint}\n"

    try:
        text = await _ollama_vision_chat(prompt, image_bytes)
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
    except NotFoodError:
        raise
    except Exception as exc:
        log.exception("K2 Think scoring failed; falling back to heuristic: %s", exc)
        return _heuristic_score(item_name)
