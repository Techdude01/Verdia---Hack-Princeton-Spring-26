"""Vision backend registry.

Each backend knows how to (a) build an HTTP request for a multimodal chat
turn and (b) extract the assistant text from the response. The transport
layer (httpx + retry + semaphore) lives in `scoring.gemini` so backends
stay declarative and easy to add.

Toggle via `VISION_BACKEND` env var: "ollama" | "lmstudio" | "gemini".
"""

from __future__ import annotations

import base64
import logging
from dataclasses import dataclass
from typing import Any, Protocol

from app.config import get_settings

log = logging.getLogger(__name__)

OLLAMA = "ollama"
LMSTUDIO = "lmstudio"
GEMINI = "gemini"


@dataclass(frozen=True)
class VisionRequest:
    """Wire-level request a backend wants to send."""

    url: str
    headers: dict[str, str]
    payload: dict[str, Any]


class VisionBackend(Protocol):
    name: str

    def model_name(self) -> str:
        ...

    def build(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image_bytes: bytes,
        mime_type: str,
        json_mode: bool,
    ) -> VisionRequest:
        ...

    def parse(self, data: dict[str, Any]) -> str:
        ...


class _OllamaBackend:
    name = OLLAMA

    def model_name(self) -> str:
        return get_settings().OLLAMA_VISION_MODEL

    def build(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image_bytes: bytes,
        mime_type: str,
        json_mode: bool,
    ) -> VisionRequest:
        settings = get_settings()
        encoded = base64.b64encode(image_bytes).decode("ascii")
        payload: dict[str, Any] = {
            "model": settings.OLLAMA_VISION_MODEL,
            "stream": False,
            "options": {"temperature": 0.2 if json_mode else 0.0, "top_p": 0.9},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt, "images": [encoded]},
            ],
        }
        if json_mode:
            payload["format"] = "json"
        return VisionRequest(url=settings.OLLAMA_API_URL, headers={}, payload=payload)

    def parse(self, data: dict[str, Any]) -> str:
        content = str((data.get("message") or {}).get("content", "")).strip()
        if not content:
            raise ValueError("Empty response content from Ollama vision model")
        return content


class _LmStudioBackend:
    name = LMSTUDIO

    def model_name(self) -> str:
        return get_settings().LMSTUDIO_VISION_MODEL

    def build(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image_bytes: bytes,
        mime_type: str,
        json_mode: bool,
    ) -> VisionRequest:
        settings = get_settings()
        encoded = base64.b64encode(image_bytes).decode("ascii")
        image_data_url = f"data:{mime_type or 'image/jpeg'};base64,{encoded}"
        payload: dict[str, Any] = {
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
        headers = {"Authorization": f"Bearer {settings.LMSTUDIO_API_KEY or 'lm-studio'}"}
        return VisionRequest(url=settings.LMSTUDIO_API_URL, headers=headers, payload=payload)

    def parse(self, data: dict[str, Any]) -> str:
        choices = data.get("choices") or []
        message = (choices[0].get("message") if choices else {}) or {}
        content = str(message.get("content", "")).strip()
        if not content:
            raise ValueError("Empty response content from LM Studio vision model")
        return content


class _GeminiBackend:
    """Cloud Gemma via Google's Gemini API (`generateContent`).

    Gemma models on the Gemini API don't accept a separate system role, so
    the system prompt is folded into the single user turn.
    """

    name = GEMINI

    def model_name(self) -> str:
        return get_settings().GEMINI_VISION_MODEL

    def build(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image_bytes: bytes,
        mime_type: str,
        json_mode: bool,
    ) -> VisionRequest:
        settings = get_settings()
        api_key = (settings.GEMINI_API_KEY or "").strip()
        if not api_key or api_key.lower().startswith("your-"):
            raise RuntimeError(
                "GEMINI_API_KEY is not set; cannot use cloud Gemma backend"
            )
        encoded = base64.b64encode(image_bytes).decode("ascii")
        url = settings.GEMINI_API_URL.format(model=settings.GEMINI_VISION_MODEL)
        combined_text = f"{system_prompt.strip()}\n\n{user_prompt.strip()}"
        generation_config: dict[str, Any] = {
            "temperature": 0.2 if json_mode else 0.0,
            "topP": 0.9,
        }
        if json_mode:
            generation_config["responseMimeType"] = "application/json"
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": combined_text},
                        {
                            "inline_data": {
                                "mime_type": mime_type or "image/jpeg",
                                "data": encoded,
                            }
                        },
                    ],
                }
            ],
            "generationConfig": generation_config,
        }
        headers = {
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        }
        return VisionRequest(url=url, headers=headers, payload=payload)

    def parse(self, data: dict[str, Any]) -> str:
        candidates = data.get("candidates") or []
        if not candidates:
            raise ValueError("Gemini API returned no candidates")
        parts = ((candidates[0].get("content") or {}).get("parts")) or []
        text = "".join(str(part.get("text", "")) for part in parts).strip()
        if not text:
            raise ValueError("Empty response content from Gemini API")
        return text


_REGISTRY: dict[str, VisionBackend] = {
    OLLAMA: _OllamaBackend(),
    LMSTUDIO: _LmStudioBackend(),
    GEMINI: _GeminiBackend(),
}


def get_backend(name: str | None = None) -> VisionBackend:
    """Return the active vision backend, falling back to ollama on unknown names."""
    requested = (name or get_settings().VISION_BACKEND or OLLAMA).strip().lower()
    backend = _REGISTRY.get(requested)
    if backend is None:
        log.warning("Unknown VISION_BACKEND=%r, falling back to %s", requested, OLLAMA)
        return _REGISTRY[OLLAMA]
    return backend


def available_backends() -> list[str]:
    return list(_REGISTRY.keys())
