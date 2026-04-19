"""Async client for the KnotAPI sandbox + production REST surface.

Knot's API is small (Basic Auth, JSON in, JSON out) so we keep a single
`KnotClient` class that owns the credentials and a shared httpx client.
Module-level async functions are preserved as thin wrappers for callers
that already do `from app.ingestion import knot_client`.

Only the Transaction Link surface is wrapped here:
  - `POST /session/create`
  - `POST /transactions/sync`
  - `GET  /transactions/{id}`
  - `GET  /transactions/list`              (legacy polling)

All non-2xx responses are translated into typed `KnotError` subclasses
(see `knot_errors.py`) so routers can map them to HTTP status codes
without sniffing Knot's error envelope themselves.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import httpx

from app.config import get_settings
from app.ingestion.knot_errors import KnotError, from_response

log = logging.getLogger(__name__)

_BASE_URL = {
    "development": "https://development.knotapi.com",
    "production": "https://production.knotapi.com",
}
_DEFAULT_TIMEOUT = 10.0
_SYNC_TIMEOUT = 20.0
_TRANSACTION_TIMEOUT = 20.0
_SYNC_LIMIT_MIN = 1
_SYNC_LIMIT_MAX = 100


@dataclass(frozen=True)
class KnotClient:
    """Encapsulates Knot credentials + environment for one set of API calls."""

    client_id: str
    secret: str
    env: str = "development"

    @property
    def base_url(self) -> str:
        return _BASE_URL.get(self.env, _BASE_URL["development"])

    @property
    def has_credentials(self) -> bool:
        return bool(self.client_id and self.secret)

    def _auth(self) -> tuple[str, str]:
        return self.client_id, self.secret

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        timeout: float = _DEFAULT_TIMEOUT,
    ) -> dict[str, Any] | list[Any]:
        url = f"{self.base_url}{path}"
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.request(
                method,
                url,
                json=json,
                params=params,
                auth=self._auth(),
            )
        if response.is_success:
            try:
                return response.json()
            except ValueError:
                return {}
        try:
            payload = response.json()
            payload = payload if isinstance(payload, dict) else {"raw": payload}
        except ValueError:
            payload = {"raw": response.text}
        fallback = f"Knot {method} {path} failed with HTTP {response.status_code}"
        log.warning(
            "Knot API error: status=%s path=%s payload=%s",
            response.status_code,
            path,
            payload,
        )
        raise from_response(
            status_code=response.status_code,
            payload=payload,
            fallback_message=fallback,
        )

    async def create_session(
        self,
        *,
        external_user_id: str,
        product: str = "transaction_link",
    ) -> dict[str, Any]:
        if not self.has_credentials:
            log.warning("Knot creds missing; returning stub session for demo")
            return {
                "session_id": f"sandbox-session-{external_user_id}",
                "session_token": "sandbox-token",
                "client_id": "",
                "environment": self.env,
                "stub": True,
            }
        data = await self._request(
            "POST",
            "/session/create",
            json={"type": product, "external_user_id": external_user_id},
        )
        if not isinstance(data, dict):
            return {"session_id": None, "raw": data}
        if data.get("session") and not data.get("session_id"):
            data["session_id"] = data["session"]
        data.setdefault("client_id", self.client_id)
        data.setdefault("environment", self.env)
        return data

    async def fetch_transactions(
        self,
        *,
        external_user_id: str,
        merchant_id: str | int | None = None,
    ) -> list[dict[str, Any]]:
        if not self.has_credentials:
            return []
        params: dict[str, Any] = {"external_user_id": external_user_id}
        if merchant_id is not None:
            params["merchant_id"] = merchant_id
        data = await self._request("GET", "/transactions/list", params=params)
        if isinstance(data, dict):
            transactions = data.get("transactions", [])
            return list(transactions) if isinstance(transactions, list) else []
        return list(data) if isinstance(data, list) else []

    async def sync_transactions(
        self,
        *,
        external_user_id: str,
        merchant_id: int,
        cursor: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        if not self.has_credentials:
            return {
                "merchant": {"id": merchant_id},
                "transactions": [],
                "next_cursor": cursor,
                "limit": limit,
            }
        clamped_limit = max(_SYNC_LIMIT_MIN, min(limit, _SYNC_LIMIT_MAX))
        payload: dict[str, Any] = {
            "external_user_id": external_user_id,
            "merchant_id": merchant_id,
            "limit": clamped_limit,
        }
        if cursor:
            payload["cursor"] = cursor
        data = await self._request(
            "POST",
            "/transactions/sync",
            json=payload,
            timeout=_SYNC_TIMEOUT,
        )
        if isinstance(data, dict):
            return data
        return {"transactions": list(data) if isinstance(data, list) else []}

    async def get_transaction_by_id(self, transaction_id: str) -> dict[str, Any]:
        data = await self._request(
            "GET",
            f"/transactions/{transaction_id}",
            timeout=_TRANSACTION_TIMEOUT,
        )
        return data if isinstance(data, dict) else {}

    async def disconnect_account(
        self,
        *,
        external_user_id: str,
        merchant_id: int,
    ) -> dict[str, Any]:
        """Disconnect a previously linked merchant account at Knot.

        Used to clear half-linked / "Card not added" state when the user
        entered bad merchant credentials and the SDK widget is now stuck.
        Returns a stub OK if Knot creds are missing so demo mode keeps working.
        """
        if not self.has_credentials:
            return {"ok": True, "stub": True, "merchant_id": merchant_id}
        data = await self._request(
            "POST",
            "/accounts/unlink",
            json={"external_user_id": external_user_id, "merchant_id": merchant_id},
        )
        return data if isinstance(data, dict) else {"ok": True}


@lru_cache
def get_knot_client() -> KnotClient:
    settings = get_settings()
    return KnotClient(
        client_id=settings.KNOT_CLIENT_ID,
        secret=settings.KNOT_SECRET,
        env=settings.KNOT_ENV,
    )


async def create_session(
    external_user_id: str,
    product: str = "transaction_link",
) -> dict[str, Any]:
    return await get_knot_client().create_session(
        external_user_id=external_user_id,
        product=product,
    )


async def fetch_transactions(
    external_user_id: str,
    merchant_id: str | int | None = None,
) -> list[dict[str, Any]]:
    return await get_knot_client().fetch_transactions(
        external_user_id=external_user_id,
        merchant_id=merchant_id,
    )


async def sync_transactions(
    external_user_id: str,
    merchant_id: int,
    cursor: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    return await get_knot_client().sync_transactions(
        external_user_id=external_user_id,
        merchant_id=merchant_id,
        cursor=cursor,
        limit=limit,
    )


async def get_transaction_by_id(transaction_id: str) -> dict[str, Any]:
    return await get_knot_client().get_transaction_by_id(transaction_id)


async def disconnect_account(
    external_user_id: str,
    merchant_id: int,
) -> dict[str, Any]:
    return await get_knot_client().disconnect_account(
        external_user_id=external_user_id,
        merchant_id=merchant_id,
    )


__all__ = [
    "KnotClient",
    "KnotError",
    "create_session",
    "disconnect_account",
    "fetch_transactions",
    "get_knot_client",
    "get_transaction_by_id",
    "sync_transactions",
]
