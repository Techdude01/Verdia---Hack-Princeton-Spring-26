"""K2 Think scoring + multimodal vision parsing.

Hot path is the single-call async `score_food_async`. The legacy agentic
`run_agent` flow is kept for opt-in (`K2THINK_USE_AGENT=true`) when a task
genuinely needs Tavily search; the default path is one HTTP round-trip.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import threading
from collections import OrderedDict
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
_K2_SEMAPHORE = asyncio.Semaphore(max(1, int(settings.K2THINK_MAX_CONCURRENT_REQUESTS)))
_VISION_SEMAPHORE = asyncio.Semaphore(max(1, int(settings.VISION_MAX_CONCURRENT_REQUESTS)))


class NotFoodError(ValueError):
    """Raised when the item is not a food or drink."""


VISION_BACKEND_OLLAMA = "ollama"
VISION_BACKEND_LMSTUDIO = "lmstudio"

_JSON_VISION_SYSTEM_PROMPT = (
    "You parse food/drink photos into JSON for a clinical nutrition app.\n"
    "\n"
    "PROCEDURE (follow in order):\n"
    "1. OCR first. Read every visible word, logo, and number on packaging, cans, bottles, "
    "menus, or labels exactly as printed. Treat the printed brand name as the source of truth "
    "for packaged products.\n"
    "2. Visual analysis second. Only after OCR, examine shape, color, texture, and plating.\n"
    "3. Naming. Use the OCR brand + flavor verbatim for packaged items "
    "(e.g. 'Celsius Sparkling Orange', not 'orange juice'). For prepared dishes, use the "
    "specific dish name from the most plausible cuisine, not a Western lookalike.\n"
    "\n"
    "STRICT RULES:\n"
    "- Never invent, complete, or guess OCR text. Only report characters that are clearly legible. "
    "If a brand is partially visible, report only the readable fragment in ocr_text.\n"
    "- Never substitute a more familiar product or dish for what is actually shown. "
    "Do NOT map Celsius -> orange juice / Sprite, dal/daal -> Greek curry, biryani -> fried rice, "
    "congee -> oatmeal, miso soup -> chicken broth, etc.\n"
    "- For canned or bottled drinks: if you cannot read a brand, name it generically by visible "
    "attributes (e.g. 'unidentified energy drink, orange-colored can') and lower confidence "
    "to <= 0.4. Do NOT default to common sodas or juices.\n"
    "- For South Asian, East Asian, Middle Eastern, African, or Latin American dishes, prefer "
    "the authentic name (dal, daal, dosa, pho, congee, injera, tagine, ceviche) over a Western "
    "approximation.\n"
    "- If the image shows a plated/cooked dish, do not output a packaged-beverage label.\n"
    "- If no clear text is visible, set ocr_text to null and cap confidence at 0.6.\n"
    "- If you are uncertain between two items, pick the more visually-supported one and lower "
    "confidence accordingly; never blend them.\n"
    "\n"
    "Return strict JSON with keys: is_food, confidence, items, serving_unit, notes, ingredients, ocr_text."
)

_CONTEXT_VISION_SYSTEM_PROMPT = (
    "You are a visual evidence extractor for food images.\n"
    "Always perform OCR before naming an item; brand text on packaging is the source of truth.\n"
    "Provide short factual context only from visible evidence.\n"
    "Never fabricate, autocomplete, or guess OCR text. Report only legible characters.\n"
    "Never replace what is shown with a more familiar product or dish "
    "(no 'Celsius -> orange juice', no 'dal -> Greek curry').\n"
    "For packaged beverages, prefer visible brand text over generic drink guesses; "
    "if unreadable, say so and stay generic.\n"
    "For ethnic prepared dishes, prefer authentic dish names over Western approximations."
)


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
    ingredients: list[str]
    ocr_text: str | None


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
    ingredients: list[str] = Field(default_factory=list)
    ocr_text: str | None = None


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


def score_food_heuristic(item_name: str) -> FoodScoreResult:
    """Public wrapper for deterministic heuristic fallback scoring."""
    return _heuristic_score(item_name)


def _prompt(
    item_name: str,
    sku: Optional[str],
    quantity: float,
    profile: dict[str, Any],
    evidence: Optional[dict[str, Any]] = None,
) -> str:
    age = profile.get("age", 45)
    a1c = profile.get("baseline_A1C", 5.9)
    conditions = ", ".join(profile.get("conditions", []) or ["none"])
    prompt = (
        "You are a clinical nutrition assistant scoring purchased foods for metabolic risk.\n"
        "IMPORTANT: If the item is NOT a food or drink (e.g. furniture, electronics, clothing, toiletries), "
        "return ONLY: {\"not_food\": true, \"reasoning\": \"one concise sentence why it is not a food or drink\"}\n"
        "Otherwise return strict JSON with keys: metabolic_risk_score, glycemic_impact, reasoning.\n"
        "Rules:\n"
        "- metabolic_risk_score must be an integer from 0 to 100 where higher is worse.\n"
        "- glycemic_impact must be one of: low, medium, high.\n"
        "- reasoning must be one short sentence (<=22 words) grounded in glycemic load, refined carbohydrates, added sugar, fiber, and portion size.\n"
        "- Be specific to the food and user context.\n"
        "- If image evidence is present and the provided food name is generic or uncertain, infer the most likely food from evidence before scoring.\n"
        "- Treat OCR as noisy unless clearly plausible for the pictured item.\n"
        "- Do not use placeholders like 'This food is ...' or end with ellipses.\n"
        f"User context: age={age}, baseline_A1C={a1c}, existing_conditions={conditions}\n"
        f"Food: {item_name} (SKU {sku or 'n/a'}), quantity={quantity}"
    )
    if settings.K2THINK_USE_AGENT:
        prompt += "\nIf needed, you may use tavily_search for external product facts."
    if evidence:
        prompt += (
            "\nAdditional evidence from image/OCR (use when relevant and trustworthy):\n"
            f"{json.dumps(evidence, ensure_ascii=False, separators=(',', ':'))}"
        )
    return prompt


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
        reason = str(data.get("reasoning", "")).strip() or "Item is not a food or drink."
        lowered = reason.lower()
        if (
            "<one sentence" in lowered
            or "one sentence why it is not a food or drink" in lowered
            or "one concise sentence why it is not a food or drink" in lowered
        ):
            raise ValueError("K2 Think returned template placeholder for not_food reasoning")
        raise NotFoodError(reason)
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


_GENERIC_VISION_LABELS = {
    "food",
    "meal",
    "drink",
    "beverage",
    "water",
    "coffee",
    "tea",
    "juice",
    "soda",
    "energy drink",
}


def _tokenize_text(value: str) -> set[str]:
    cleaned = "".join(ch if ch.isalnum() else " " for ch in value.lower())
    return {part for part in cleaned.split() if len(part) > 2}


def _has_hint_match(item_name: str, hint: str) -> bool:
    item_tokens = _tokenize_text(item_name)
    hint_tokens = _tokenize_text(hint)
    if not item_tokens or not hint_tokens:
        return False
    if item_tokens & hint_tokens:
        return True
    item_joined = " ".join(sorted(item_tokens))
    hint_joined = " ".join(sorted(hint_tokens))
    return item_joined in hint_joined or hint_joined in item_joined


def compute_effective_vision_confidence(
    result: FoodImageResult,
    item_hint: str | None = None,
) -> tuple[float, list[str]]:
    effective = float(result.confidence)
    reasons: list[str] = []
    primary = result.item_name.strip().lower()
    hint = (item_hint or "").strip()

    if primary in _GENERIC_VISION_LABELS:
        effective = min(effective, 0.42)
        reasons.append("generic-label")
    if not result.ocr_text:
        effective = min(effective, 0.7)
        reasons.append("missing-ocr-text")
    if hint and not _has_hint_match(result.item_name, hint):
        effective = min(effective, 0.35)
        reasons.append("hint-mismatch")

    effective = max(0.0, min(1.0, effective))
    return effective, reasons


_VISION_MAX_DIMENSION = 1024
_VISION_JPEG_QUALITY = 85


def normalize_image_for_vision(image_bytes: bytes) -> tuple[bytes, str]:
    """Downscale + JPEG-encode the upload so vision models stay fast."""
    try:
        with Image.open(BytesIO(image_bytes)) as image:
            normalized = ImageOps.exif_transpose(image)
            if normalized.mode != "RGB":
                normalized = normalized.convert("RGB")
            normalized.thumbnail((_VISION_MAX_DIMENSION, _VISION_MAX_DIMENSION))
            out = BytesIO()
            normalized.save(out, format="JPEG", quality=_VISION_JPEG_QUALITY, optimize=True)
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
    ocr_text = payload.ocr_text.strip() if payload.ocr_text else None
    reasoning = notes or "Vision parser returned no additional notes."
    return FoodImageResult(
        item_name=first.name[:255],
        quantity=first.quantity,
        reasoning=reasoning,
        model_version=_active_vision_model_name(),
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
        ingredients=[part.strip() for part in payload.ingredients if part.strip()],
        ocr_text=ocr_text,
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
        items=[
            FoodImageItemResult(
                name=fallback_name, quantity=1.0, serving_unit="serving"
            )
        ],
        serving_unit="serving",
        notes=reason,
        ingredients=[],
        ocr_text=None,
    )


def _active_vision_backend() -> str:
    backend = (settings.VISION_BACKEND or VISION_BACKEND_OLLAMA).strip().lower()
    if backend not in {VISION_BACKEND_OLLAMA, VISION_BACKEND_LMSTUDIO}:
        log.warning("Unknown VISION_BACKEND=%r, falling back to ollama", backend)
        return VISION_BACKEND_OLLAMA
    return backend


def _active_vision_model_name() -> str:
    if _active_vision_backend() == VISION_BACKEND_LMSTUDIO:
        return settings.LMSTUDIO_VISION_MODEL
    return settings.OLLAMA_VISION_MODEL


def _build_ollama_payload(
    *, system_prompt: str, user_prompt: str, encoded_image: str, json_mode: bool
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": settings.OLLAMA_VISION_MODEL,
        "stream": False,
        "options": {"temperature": 0.2 if json_mode else 0.0, "top_p": 0.9},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt, "images": [encoded_image]},
        ],
    }
    if json_mode:
        payload["format"] = "json"
    return payload


def _build_lmstudio_payload(
    *, system_prompt: str, user_prompt: str, encoded_image: str, mime_type: str, json_mode: bool
) -> dict[str, Any]:
    image_data_url = f"data:{mime_type or 'image/jpeg'};base64,{encoded_image}"
    return {
        "model": settings.LMSTUDIO_VISION_MODEL,
        "stream": False,
        "temperature": 0.2 if json_mode else 0.0,
        "top_p": 0.9,
        "messages": [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_prompt},
                    {"type": "image_url", "image_url": {"url": image_data_url}},
                ],
            },
        ],
    }


async def _post_vision_with_retry(
    *, url: str, payload: dict[str, Any], headers: Optional[dict[str, str]] = None
) -> dict[str, Any]:
    timeout_s = max(1.0, float(settings.OLLAMA_VISION_TIMEOUT_SECONDS))
    max_retries = max(1, int(settings.OLLAMA_VISION_MAX_RETRIES))
    timeout = httpx.Timeout(timeout_s, connect=min(3.0, timeout_s))
    async with _VISION_SEMAPHORE:
        async with httpx.AsyncClient(timeout=timeout) as client:
            for attempt in range(max_retries):
                try:
                    response = await client.post(url, json=payload, headers=headers)
                    response.raise_for_status()
                    return response.json()
                except (httpx.HTTPError, ValueError) as exc:
                    if attempt == max_retries - 1:
                        raise
                    backoff = 0.35 * (2**attempt)
                    log.warning(
                        "Retrying vision call after error (%s/%s): %s",
                        attempt + 1,
                        max_retries,
                        exc,
                    )
                    await asyncio.sleep(backoff)
    raise RuntimeError("Unreachable vision retry state")


async def _call_vision_chat(
    *,
    system_prompt: str,
    user_prompt: str,
    image_bytes: bytes,
    mime_type: str = "image/jpeg",
    json_mode: bool = False,
) -> str:
    encoded_image = base64.b64encode(image_bytes).decode("ascii")
    backend = _active_vision_backend()
    if backend == VISION_BACKEND_LMSTUDIO:
        payload = _build_lmstudio_payload(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            encoded_image=encoded_image,
            mime_type=mime_type,
            json_mode=json_mode,
        )
        headers = {"Authorization": f"Bearer {settings.LMSTUDIO_API_KEY or 'lm-studio'}"}
        data = await _post_vision_with_retry(
            url=settings.LMSTUDIO_API_URL, payload=payload, headers=headers
        )
        choices = data.get("choices") or []
        message = (choices[0].get("message") if choices else {}) or {}
        content = str(message.get("content", "")).strip()
        if not content:
            raise ValueError("Empty response content from LM Studio vision model")
        return content

    payload = _build_ollama_payload(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        encoded_image=encoded_image,
        json_mode=json_mode,
    )
    data = await _post_vision_with_retry(url=settings.OLLAMA_API_URL, payload=payload)
    content = str((data.get("message") or {}).get("content", "")).strip()
    if not content:
        raise ValueError("Empty response content from Ollama vision model")
    return content


async def _ollama_vision_chat(prompt: str, image_bytes: bytes) -> str:
    """Backward-compatible JSON vision call. Routes through the active backend."""
    return await _call_vision_chat(
        system_prompt=_JSON_VISION_SYSTEM_PROMPT,
        user_prompt=prompt,
        image_bytes=image_bytes,
        json_mode=True,
    )


async def scan_food_image_context(
    image_bytes: bytes,
    mime_type: str,
    profile: Optional[dict[str, Any]] = None,
    item_hint: Optional[str] = None,
) -> dict[str, str | None]:
    profile = profile or {}
    hint = (item_hint or "").strip()
    age = profile.get("age", 45)
    a1c = profile.get("baseline_A1C", 5.9)
    conditions = ", ".join(profile.get("conditions", []) or ["none"])

    prompt = (
        "Describe only what is visibly present in this food/drink image.\n"
        "Return plain text with sections:\n"
        "Observed item(s): ...\n"
        "Visual details: ...\n"
        "Possible ingredients: ...\n"
        "Visible text: ...\n"
        "Uncertainty: ...\n"
        "Procedure: read every visible word/logo (OCR) FIRST, then describe visuals.\n"
        "Rules:\n"
        "- Do not output JSON.\n"
        "- Do not invent OCR or branded product names; never autocomplete partially readable text.\n"
        "- For cans/bottles/packaged drinks, transcribe the brand and flavor verbatim before naming the item.\n"
        "- If label text is partial, list only the exact readable characters/words and mark uncertainty.\n"
        "- Do not substitute a more familiar product for what is shown:\n"
        "    * a Celsius can is NOT orange juice or Sprite, even if orange-colored.\n"
        "    * dal/daal is NOT Greek curry or generic 'lentil soup'.\n"
        "    * biryani is NOT fried rice; pho is NOT ramen; congee is NOT oatmeal.\n"
        "- For ethnic dishes (South Asian, East Asian, Middle Eastern, African, Latin American), prefer the authentic dish name.\n"
        "- If no text is clearly readable, write 'Visible text: none' and increase Uncertainty.\n"
        "- Keep it concise and factual.\n"
        f"- image_mime_type: {mime_type}\n"
        f"- user_context: age={age}, baseline_A1C={a1c}, existing_conditions={conditions}\n"
    )
    if hint:
        prompt += f"- optional_user_hint: {hint}\n"

    content = await _call_vision_chat(
        system_prompt=_CONTEXT_VISION_SYSTEM_PROMPT,
        user_prompt=prompt,
        image_bytes=image_bytes,
        mime_type=mime_type,
        json_mode=False,
    )
    return {"context": content, "model_version": _active_vision_model_name()}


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
        '  "notes": string|null,\n'
        '  "ingredients": [string],\n'
        '  "ocr_text": string|null\n'
        "}\n"
        "WORKFLOW:\n"
        "1. Read every visible word/logo on packaging or menu (OCR) before guessing.\n"
        "2. Use the printed brand and flavor verbatim for packaged products.\n"
        "3. For prepared meals, name the specific dish from the most plausible cuisine of origin.\n"
        "Rules:\n"
        "- confidence reflects certainty from OCR + visual evidence.\n"
        "- never invent, autocomplete, or hallucinate OCR; report only characters that are unambiguously legible.\n"
        "- never replace the actual product/dish with a more familiar one. Counter-examples to AVOID:\n"
        "    * Celsius can -> 'orange juice' or 'Sprite'  (correct: 'Celsius Sparkling <flavor>')\n"
        "    * dal / daal -> 'Greek curry' or 'lentil soup'  (correct: 'dal' or 'daal')\n"
        "    * biryani -> 'fried rice'; congee -> 'oatmeal'; pho -> 'ramen'; tagine -> 'stew'.\n"
        "- if a brand or flavor is only partially readable, name it as 'partial: <readable fragment>' and lower confidence.\n"
        "- if no text is clearly readable on a packaged item, describe it generically (e.g. 'unidentified orange energy drink can'), set ocr_text to null, cap confidence at 0.5, and do NOT default to common sodas/juices.\n"
        "- when the photo shows a plated/cooked dish, prefer the authentic dish name over any packaged-beverage label.\n"
        "- prefer authentic names for South Asian, East Asian, Middle Eastern, African, and Latin American dishes (dal, dosa, pho, congee, injera, tagine, ceviche, mole) over Western approximations.\n"
        "- include ingredient clues in ingredients when label/menu text provides them.\n"
        "- keep notes short; include OCR text snippets only when useful.\n"
        "- item name should be concise and specific (brand + flavor for packaged, dish name + key qualifier for meals).\n"
        "- quantity must be in servings and > 0.\n"
        f"- image_mime_type: {mime_type}\n"
        f"- user_context: age={age}, baseline_A1C={a1c}, existing_conditions={conditions}\n"
    )
    if hint:
        prompt += f"- optional_user_hint: {hint}\n"

    try:
        text = await _call_vision_chat(
            system_prompt=_JSON_VISION_SYSTEM_PROMPT,
            user_prompt=prompt,
            image_bytes=image_bytes,
            mime_type=mime_type,
            json_mode=True,
        )
        parsed = _parse_image_response(text)
        parsed.model_version = _active_vision_model_name()
        return parsed
    except Exception as exc:
        log.exception("Vision scan failed; using fallback label: %s", exc)
        return _fallback_image_result(
            hint,
            "Image parsing failed locally; using hint/generic label so scoring can continue.",
        )


def _validated_score_result(result: FoodScoreResult) -> FoodScoreResult:
    if _reasoning_is_incomplete(result.reasoning):
        raise ValueError(f"Incomplete reasoning from K2 Think: {result.reasoning!r}")
    return result


_QUANTITY_BUCKETS: tuple[float, ...] = (0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0)


def _bucket_quantity(quantity: float) -> float:
    for bucket in _QUANTITY_BUCKETS:
        if quantity <= bucket:
            return bucket
    return _QUANTITY_BUCKETS[-1]


def _profile_band(profile: dict[str, Any]) -> str:
    a1c = float(profile.get("baseline_A1C") or 5.9)
    if a1c >= 6.5:
        return "diabetic"
    if a1c >= 5.7:
        return "prediabetic"
    return "normal"


def _score_cache_key(
    item_name: str,
    sku: Optional[str],
    quantity: float,
    profile: dict[str, Any],
) -> str:
    name_key = (item_name or "").strip().lower()
    sku_key = (sku or "").strip().lower()
    return f"{name_key}|{sku_key}|{_bucket_quantity(quantity)}|{_profile_band(profile)}"


_score_cache: "OrderedDict[str, FoodScoreResult]" = OrderedDict()


def _cache_get(key: str) -> Optional[FoodScoreResult]:
    result = _score_cache.get(key)
    if result is not None:
        _score_cache.move_to_end(key)
    return result


def _cache_put(key: str, value: FoodScoreResult) -> None:
    _score_cache[key] = value
    _score_cache.move_to_end(key)
    while len(_score_cache) > settings.SCORE_CACHE_SIZE:
        _score_cache.popitem(last=False)


def _build_score_messages(prompt: str) -> list[dict[str, str]]:
    return [
        {
            "role": "system",
            "content": (
                "You are a clinical nutrition assistant. "
                "Reply with a single strict JSON object. No markdown, no prose."
            ),
        },
        {"role": "user", "content": prompt},
    ]


def _extract_k2_stream_text(event: dict[str, Any]) -> str:
    choices = event.get("choices") or []
    if not choices:
        return ""
    delta = choices[0].get("delta") or {}
    content = delta.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            part.get("text", "") if isinstance(part, dict) else str(part)
            for part in content
        )
    return ""


def _extract_k2_non_stream_text(payload: dict[str, Any]) -> str:
    choices = payload.get("choices") or []
    if not choices:
        raise ValueError("K2 Think returned no choices")
    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") if isinstance(part, dict) else str(part)
            for part in content
        )
    text = str(content or "").strip()
    if not text:
        raise ValueError("K2 Think returned empty content")
    return text


async def _k2_chat_json(prompt: str) -> str:
    """Single-shot async K2 Think chat that returns the model text."""
    payload = {
        "model": settings.K2THINK_MODEL,
        "stream": True,
        "temperature": 0.1,
        "messages": _build_score_messages(prompt),
        "max_tokens": max(40, int(settings.K2THINK_MAX_OUTPUT_TOKENS)),
    }
    headers = {
        "Authorization": f"Bearer {(settings.K2THINK_API_KEY or '').strip()}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    timeout = httpx.Timeout(
        max(2.0, float(settings.K2THINK_TIMEOUT_SECONDS)),
        connect=2.0,
    )
    chunks: list[str] = []
    async with _K2_SEMAPHORE:
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream(
                "POST",
                settings.K2THINK_API_URL,
                json=payload,
                headers=headers,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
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

                    streamed = _extract_k2_stream_text(event)
                    if streamed:
                        chunks.append(streamed)
                        continue

                    # Some gateways return a single non-stream payload even when stream=true.
                    try:
                        return _extract_k2_non_stream_text(event)
                    except ValueError:
                        continue

    text = "".join(chunks).strip()
    if not text:
        raise ValueError("K2 Think returned empty content")
    return text


async def _score_food_via_agent(prompt: str) -> FoodScoreResult:
    """Opt-in fallback that uses the agent loop (Tavily-capable)."""
    agent_result = await asyncio.to_thread(run_agent, prompt, max_iterations=3)
    if not agent_result.final_answer:
        raise ValueError("Empty final answer from K2 Think agent")
    return _validated_score_result(_parse_score_response(agent_result.final_answer))


async def _score_food_via_chat(prompt: str) -> FoodScoreResult:
    text = await _k2_chat_json(prompt)
    return _validated_score_result(_parse_score_response(text))


async def score_food_async(
    item_name: str,
    sku: Optional[str] = None,
    quantity: float = 1.0,
    profile: Optional[dict] = None,
    evidence: Optional[dict[str, Any]] = None,
) -> FoodScoreResult:
    """Fast async scoring with cache + single LLM round-trip + heuristic fallback."""
    profile = profile or {}

    api_key = (settings.K2THINK_API_KEY or "").strip()
    if not api_key or api_key.lower().startswith("your-"):
        log.warning(
            "K2THINK_API_KEY not set; using heuristic scorer for '%s'", item_name
        )
        return _heuristic_score(item_name)

    cache_key = _score_cache_key(item_name, sku, quantity, profile)
    cached = _cache_get(cache_key) if not evidence else None
    if cached is not None:
        return cached

    prompt = _prompt(
        item_name=item_name,
        sku=sku,
        quantity=quantity,
        profile=profile,
        evidence=evidence,
    )
    runner = _score_food_via_agent if settings.K2THINK_USE_AGENT else _score_food_via_chat
    max_attempts = max(1, int(settings.K2THINK_MAX_RETRIES) + 1)

    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            result = await runner(prompt)
            if not evidence:
                _cache_put(cache_key, result)
            return result
        except NotFoodError:
            raise
        except Exception as exc:
            last_exc = exc
            log.warning(
                "K2 Think scoring attempt %s/%s failed for '%s': %s",
                attempt + 1,
                max_attempts,
                item_name,
                exc,
            )
    log.exception(
        "K2 Think scoring exhausted retries; falling back to heuristic: %s", last_exc
    )
    return _heuristic_score(item_name)


def score_food(
    item_name: str,
    sku: Optional[str] = None,
    quantity: float = 1.0,
    profile: Optional[dict] = None,
    evidence: Optional[dict[str, Any]] = None,
) -> FoodScoreResult:
    """Synchronous wrapper kept for legacy callers (tests, background threads)."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    coro = score_food_async(
        item_name=item_name,
        sku=sku,
        quantity=quantity,
        profile=profile,
        evidence=evidence,
    )
    if loop is None or not loop.is_running():
        return asyncio.run(coro)

    result: FoodScoreResult | None = None
    error: BaseException | None = None

    def _runner() -> None:
        nonlocal result, error
        try:
            result = asyncio.run(coro)
        except BaseException as exc:  # pragma: no cover - exercised via caller path
            error = exc

    thread = threading.Thread(target=_runner, daemon=True)
    thread.start()
    thread.join()

    if error is not None:
        raise error
    if result is None:
        raise RuntimeError("score_food_async completed without a result")
    return result
