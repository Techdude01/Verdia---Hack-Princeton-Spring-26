"""Knot webhook handler: validates signature, ingests transactions into FoodEvents.

Knot posts events like TRANSACTIONS_UPDATED to our webhook URL. For each
transaction, we split line items into one FoodEvent per SKU and kick off
async scoring.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import models

log = logging.getLogger(__name__)
settings = get_settings()


def verify_signature(body: bytes, signature_header: str | None) -> bool:
    """Validate HMAC-SHA256 signature. Returns True if secret is not configured
    (dev mode) so local testing doesn't require the secret."""
    if not settings.KNOT_WEBHOOK_SECRET:
        return True
    if not signature_header:
        return False
    expected = hmac.new(
        settings.KNOT_WEBHOOK_SECRET.encode(), body, hashlib.sha256
    ).hexdigest()
    # signature headers can be "sha256=..." or just the hex
    got = signature_header.split("=", 1)[-1].strip()
    return hmac.compare_digest(expected, got)


def _parse_timestamp(value: Any) -> datetime:
    if isinstance(value, (int, float)):
        return datetime.utcfromtimestamp(value)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            pass
    return datetime.utcnow()


def ingest_transactions(db: Session, user: models.User, transactions: list[dict]) -> list[models.FoodEvent]:
    """Convert a list of Knot transactions into FoodEvent rows.

    Handles two payload shapes:
    1. Transaction with `products` list (preferred) — one FoodEvent per product.
    2. Transaction without products — one FoodEvent using the transaction description.
    """
    created: list[models.FoodEvent] = []
    for tx in transactions:
        merchant = tx.get("merchant") or tx.get("merchant_name") or tx.get("store") or "Unknown"
        occurred = _parse_timestamp(tx.get("datetime") or tx.get("date") or tx.get("timestamp"))
        products = tx.get("products") or tx.get("line_items") or []

        if products:
            for p in products:
                event = models.FoodEvent(
                    user_id=user.id,
                    source="knot",
                    sku=str(p.get("sku") or p.get("external_id") or ""),
                    merchant=merchant,
                    item_name=(p.get("name") or p.get("description") or "Unknown item")[:255],
                    quantity=float(p.get("quantity") or 1),
                    unit_price_cents=int(round(float(p.get("price") or 0) * 100)) if p.get("price") else None,
                    occurred_at=occurred,
                    raw_json=p,
                )
                db.add(event)
                created.append(event)
        else:
            desc = tx.get("description") or "Purchase"
            event = models.FoodEvent(
                user_id=user.id,
                source="knot",
                sku=None,
                merchant=merchant,
                item_name=desc[:255],
                quantity=1.0,
                unit_price_cents=int(round(float(tx.get("amount") or 0) * 100)) if tx.get("amount") else None,
                occurred_at=occurred,
                raw_json=tx,
            )
            db.add(event)
            created.append(event)

    db.commit()
    for e in created:
        db.refresh(e)
    return created
