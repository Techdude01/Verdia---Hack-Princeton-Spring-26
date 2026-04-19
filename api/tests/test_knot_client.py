"""Unit tests for the Knot client + typed errors.

We use httpx.MockTransport so no real HTTP calls happen and we can assert
on the request shape. The KnotClient is instantiated directly to bypass
the lru_cache in `get_knot_client`.
"""
from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from app.ingestion import knot_client as knot_client_module
from app.ingestion.knot_client import KnotClient
from app.ingestion.knot_errors import (
    KnotAuthError,
    KnotError,
    KnotInvalidSessionError,
    KnotMerchantUnsupportedError,
    KnotRateLimitError,
    KnotServerError,
)


_REAL_ASYNC_CLIENT = httpx.AsyncClient


def _client_with_transport(handler) -> KnotClient:
    """Return a KnotClient whose internal httpx call uses the given handler."""
    transport = httpx.MockTransport(handler)

    def _factory(*args: Any, **kwargs: Any) -> httpx.AsyncClient:
        kwargs["transport"] = transport
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    knot_client_module.httpx.AsyncClient = _factory  # type: ignore[attr-defined]
    return KnotClient(client_id="cid", secret="sec", env="development")


@pytest.fixture(autouse=True)
def _restore_async_client():
    yield
    knot_client_module.httpx.AsyncClient = _REAL_ASYNC_CLIENT


@pytest.mark.asyncio
async def test_create_session_returns_stub_when_credentials_missing():
    client = KnotClient(client_id="", secret="", env="development")
    result = await client.create_session(external_user_id="user-1")
    assert result["stub"] is True
    assert result["session_id"] == "sandbox-session-user-1"


@pytest.mark.asyncio
async def test_create_session_normalizes_session_field():
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"session": "sess-123"})

    client = _client_with_transport(handler)
    result = await client.create_session(external_user_id="user-1")
    assert captured["url"].endswith("/session/create")
    assert captured["body"] == {"type": "transaction_link", "external_user_id": "user-1"}
    assert result["session_id"] == "sess-123"
    assert result["client_id"] == "cid"
    assert result["environment"] == "development"


@pytest.mark.asyncio
async def test_invalid_session_error_is_typed():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            json={"error_code": "invalid_session", "message": "Session not found"},
        )

    client = _client_with_transport(handler)
    with pytest.raises(KnotInvalidSessionError) as info:
        await client.get_transaction_by_id("tx-1")
    assert info.value.error_code == "invalid_session"
    assert info.value.status_code == 400


@pytest.mark.asyncio
async def test_merchant_unsupported_error_is_typed():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            422,
            json={"error_code": "merchant_unsupported", "message": "Merchant 99 not available"},
        )

    client = _client_with_transport(handler)
    with pytest.raises(KnotMerchantUnsupportedError):
        await client.sync_transactions(external_user_id="u", merchant_id=99)


@pytest.mark.asyncio
async def test_auth_error_on_401():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error_code": "INVALID_API_KEYS", "message": "bad creds"})

    client = _client_with_transport(handler)
    with pytest.raises(KnotAuthError):
        await client.get_transaction_by_id("tx-1")


@pytest.mark.asyncio
async def test_rate_limit_and_server_errors():
    def rate_limit(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"message": "slow down"})

    with pytest.raises(KnotRateLimitError):
        await _client_with_transport(rate_limit).get_transaction_by_id("tx-1")

    def server_error(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"message": "down"})

    with pytest.raises(KnotServerError):
        await _client_with_transport(server_error).get_transaction_by_id("tx-1")


@pytest.mark.asyncio
async def test_get_transaction_by_id_returns_payload():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/transactions/tx-42"
        return httpx.Response(
            200,
            json={
                "id": "tx-42",
                "datetime": "2026-04-18T10:00:00Z",
                "order_status": "DELIVERED",
                "products": [{"name": "Greek Yogurt", "quantity": 1}],
            },
        )

    result = await _client_with_transport(handler).get_transaction_by_id("tx-42")
    assert result["id"] == "tx-42"
    assert result["products"][0]["name"] == "Greek Yogurt"


@pytest.mark.asyncio
async def test_sync_transactions_clamps_limit_and_includes_cursor():
    captured: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        return httpx.Response(200, json={"transactions": [], "next_cursor": None})

    client = _client_with_transport(handler)
    await client.sync_transactions(external_user_id="u", merchant_id=19, cursor="abc", limit=500)
    assert captured[0]["limit"] == 100
    assert captured[0]["cursor"] == "abc"
    assert captured[0]["merchant_id"] == 19


@pytest.mark.asyncio
async def test_disconnect_account_posts_expected_payload():
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = request.url.path
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"ok": True})

    client = _client_with_transport(handler)
    result = await client.disconnect_account(external_user_id="user-1", merchant_id=19)
    assert captured["url"] == "/accounts/unlink"
    assert captured["body"] == {"external_user_id": "user-1", "merchant_id": 19}
    assert result == {"ok": True}


@pytest.mark.asyncio
async def test_disconnect_account_stub_when_no_credentials():
    client = KnotClient(client_id="", secret="", env="development")
    result = await client.disconnect_account(external_user_id="user-1", merchant_id=19)
    assert result == {"ok": True, "stub": True, "merchant_id": 19}


@pytest.mark.asyncio
async def test_unknown_status_falls_back_to_base_knot_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(418, json={"message": "teapot"})

    client = _client_with_transport(handler)
    with pytest.raises(KnotError) as info:
        await client.get_transaction_by_id("tx-1")
    assert type(info.value) is KnotError
    assert info.value.status_code == 418
