"""Thin async client for KnotAPI sandbox.

We use Knot's "Transaction Link" product — this client handles:
- session creation for the frontend Link SDK
- fetching SKU-level transactions for a connected merchant account

Knot's API surface varies between products; this client wraps the common
REST endpoints and returns raw dicts. The service layer is responsible for
mapping payloads into our FoodEvent model.
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()

_BASE_URL = {
    "development": "https://development.knotapi.com",
    "production": "https://production.knotapi.com",
}


def _base() -> str:
    return _BASE_URL.get(settings.KNOT_ENV, _BASE_URL["development"])


def _auth() -> tuple[str, str]:
    return settings.KNOT_CLIENT_ID, settings.KNOT_SECRET


async def create_session(external_user_id: str, product: str = "transaction_link") -> dict[str, Any]:
    """Create a Link session for the frontend to open the Knot widget.

    Returns `{session_id, session_token, ...}`. The frontend uses session_id /
    token to open the Knot Link SDK; Knot then calls our webhook with the
    transaction link results.
    """
    if not settings.KNOT_CLIENT_ID or not settings.KNOT_SECRET:
        log.warning("Knot creds missing; returning stub session for demo")
        return {
            "session_id": f"sandbox-session-{external_user_id}",
            "session_token": "sandbox-token",
            "stub": True,
        }

    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(
            f"{_base()}/session/create",
            json={"external_user_id": external_user_id, "product": product, "type": "user"},
            auth=_auth(),
        )
        r.raise_for_status()
        return r.json()


async def fetch_transactions(external_user_id: str, merchant_id: str | None = None) -> list[dict[str, Any]]:
    """Fetch transactions for a linked user. Used for manual polling + seed."""
    if not settings.KNOT_CLIENT_ID or not settings.KNOT_SECRET:
        return []
    params: dict[str, Any] = {"external_user_id": external_user_id}
    if merchant_id:
        params["merchant_id"] = merchant_id
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{_base()}/transactions/list", params=params, auth=_auth())
        r.raise_for_status()
        data = r.json()
        return data.get("transactions", data) if isinstance(data, dict) else data
