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

    Returns a normalized dict containing `session_id`. Knot's API currently
    returns `session`, but the rest of the app expects `session_id`.
    """
    if not settings.KNOT_CLIENT_ID or not settings.KNOT_SECRET:
        log.warning("Knot creds missing; returning stub session for demo")
        return {
            "session_id": f"sandbox-session-{external_user_id}",
            "session_token": "sandbox-token",
            "client_id": "",
            "environment": settings.KNOT_ENV,
            "stub": True,
        }

    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(
            f"{_base()}/session/create",
            json={"external_user_id": external_user_id, "type": product},
            auth=_auth(),
        )
        r.raise_for_status()
        data = r.json()
        if isinstance(data, dict) and data.get("session") and not data.get("session_id"):
            data["session_id"] = data["session"]
        if isinstance(data, dict):
            data.setdefault("client_id", settings.KNOT_CLIENT_ID)
            data.setdefault("environment", settings.KNOT_ENV)
        return data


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


async def sync_transactions(
    external_user_id: str,
    merchant_id: int,
    cursor: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    """Sync TransactionLink data using Knot's cursor-based pagination."""
    if not settings.KNOT_CLIENT_ID or not settings.KNOT_SECRET:
        return {"merchant": {"id": merchant_id}, "transactions": [], "next_cursor": cursor, "limit": limit}

    payload: dict[str, Any] = {
        "external_user_id": external_user_id,
        "merchant_id": merchant_id,
        "limit": max(1, min(limit, 100)),
    }
    if cursor:
        payload["cursor"] = cursor

    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(f"{_base()}/transactions/sync", json=payload, auth=_auth())
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data, dict) else {"transactions": list(data)}


async def get_transaction_by_id(transaction_id: str) -> dict[str, Any]:
    """Fetch a single transaction when Knot sends UPDATED_TRANSACTIONS_AVAILABLE."""
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(f"{_base()}/transactions/{transaction_id}", auth=_auth())
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data, dict) else {}
