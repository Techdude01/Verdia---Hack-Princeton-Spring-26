from __future__ import annotations

import logging

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


def _truncate(text: str, limit: int = 220) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 3].rstrip() + "..."


def tavilySearch(query: str) -> str:
    """Return a compact multi-source summary from Tavily search results."""
    if not settings.TAVILY_API_KEY:
        raise RuntimeError("TAVILY_API_KEY not set")

    response = httpx.post(
        settings.TAVILY_API_URL,
        json={
            "api_key": settings.TAVILY_API_KEY,
            "query": query,
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True,
        },
        timeout=20.0,
    )
    response.raise_for_status()
    payload = response.json()

    parts: list[str] = []
    answer = str(payload.get("answer") or "").strip()
    if answer:
        parts.append(f"Summary: {_truncate(answer, limit=260)}")

    for result in payload.get("results") or []:
        title = str(result.get("title") or "Untitled result").strip()
        content = _truncate(str(result.get("content") or "").strip())
        url = str(result.get("url") or "").strip()
        line = f"{title}: {content}" if content else title
        if url:
            line = f"{line} ({url})"
        parts.append(line)

    if not parts:
        log.warning("Tavily returned no results for query=%r", query)
        return "No relevant Tavily results found."

    return "\n".join(parts[:4])


def tavily_search(query: str) -> str:
    return tavilySearch(query)
