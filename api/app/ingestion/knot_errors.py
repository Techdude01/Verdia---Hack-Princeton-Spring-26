"""Typed exception hierarchy for Knot API failures.

The Knot REST API returns errors in the shape:

    {"error_code": "invalid_session", "message": "..."}

The SDK side documents codes like INVALID_SESSION / EXPIRED_SESSION /
INVALID_CLIENT_ID / MERCHANT_ID_NOT_FOUND. The server-side codes are
lowercase snake_case; we normalize both forms here so callers can match
on a stable Python exception type instead of stringly-typed codes.
"""
from __future__ import annotations

from typing import Any


class KnotError(Exception):
    """Base class for any failure when calling the Knot API."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.payload = payload or {}

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return (
            f"{type(self).__name__}(status={self.status_code}, "
            f"code={self.error_code!r}, message={self.message!r})"
        )


class KnotAuthError(KnotError):
    """401 / INVALID_API_KEYS — credentials missing or wrong environment."""


class KnotInvalidSessionError(KnotError):
    """`invalid_session` / `expired_session` — session id rejected."""


class KnotMerchantUnsupportedError(KnotError):
    """`merchant_unsupported` / `merchant_id_not_found` — merchant not available."""


class KnotRateLimitError(KnotError):
    """429 — caller should back off."""


class KnotServerError(KnotError):
    """5xx — Knot is down or returned an unexpected error."""


_INVALID_SESSION_CODES = {"invalid_session", "expired_session"}
_MERCHANT_UNSUPPORTED_CODES = {
    "merchant_unsupported",
    "merchant_not_supported",
    "merchant_id_not_found",
    "unsupported_merchant",
}


def from_response(
    *,
    status_code: int,
    payload: dict[str, Any] | None,
    fallback_message: str,
) -> KnotError:
    """Map a Knot HTTP error response to the appropriate KnotError subclass."""
    payload = payload or {}
    raw_code = (
        payload.get("error_code")
        or payload.get("code")
        or payload.get("error")
        or ""
    )
    error_code = str(raw_code).lower() if raw_code else None
    message = str(payload.get("message") or payload.get("detail") or fallback_message)

    kwargs = {"status_code": status_code, "error_code": error_code, "payload": payload}

    if error_code in _INVALID_SESSION_CODES:
        return KnotInvalidSessionError(message, **kwargs)
    if error_code in _MERCHANT_UNSUPPORTED_CODES:
        return KnotMerchantUnsupportedError(message, **kwargs)
    if status_code == 401 or error_code == "invalid_api_keys":
        return KnotAuthError(message, **kwargs)
    if status_code == 429:
        return KnotRateLimitError(message, **kwargs)
    if 500 <= status_code < 600:
        return KnotServerError(message, **kwargs)
    return KnotError(message, **kwargs)
