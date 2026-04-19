"""Shared normalization helpers for Knot transaction payloads.

Lives in its own module so both `knot_client.py` (response parsing) and
`webhooks.py` (DB ingestion) can reuse the same coercion rules without
creating an import cycle.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any


def parse_timestamp(value: Any) -> datetime:
    """Best-effort conversion of Knot timestamps to a naive UTC datetime."""
    if isinstance(value, (int, float)):
        return datetime.utcfromtimestamp(value)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            pass
    return datetime.utcnow()


def to_cents(value: Any) -> int | None:
    """Convert a Knot price string (or number) to integer cents."""
    if value in (None, ""):
        return None
    try:
        return int((Decimal(str(value)) * 100).quantize(Decimal("1")))
    except (InvalidOperation, ValueError):
        return None
