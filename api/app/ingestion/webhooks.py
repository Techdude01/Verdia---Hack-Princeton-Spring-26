"""Knot webhook and sync helpers.

Handles:
- webhook signature validation
- persistent Knot account / cursor state
- idempotent ingestion of Knot transactions into FoodEvents
- follow-up sync calls for NEW_TRANSACTIONS_AVAILABLE
"""
from __future__ import annotations

import hashlib
import hmac
import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import models
from app.ingestion import knot_client
from app.ingestion._normalize import parse_timestamp as _parse_timestamp
from app.ingestion._normalize import to_cents as _to_cents

log = logging.getLogger(__name__)
settings = get_settings()

_SKIP_ORDER_STATUSES = {"CANCELLED", "REFUNDED", "RETURNED", "FAILED"}

# Knot's sandbox stamps transactions with synthetic dates that can be months or
# years behind the current date. We map every account's newest transaction to
# "today" and shift the rest by the same delta so dashboards see "live" data.
_DATE_SHIFT_THRESHOLD = timedelta(days=14)


def _date_shift_for_account(account: models.KnotAccount) -> timedelta:
    """Return the persisted date shift for this Knot account (zero if unset)."""
    raw = account.raw_json if isinstance(account.raw_json, dict) else {}
    seconds = raw.get("date_shift_seconds")
    if isinstance(seconds, (int, float)):
        return timedelta(seconds=float(seconds))
    return timedelta(0)


def _compute_date_shift(transactions: list[dict[str, Any]]) -> timedelta:
    """Compute a delta that maps the newest tx in this page to ~now.

    Returns timedelta(0) when no shift is needed (newest tx already recent).
    """
    max_dt: datetime | None = None
    for tx in transactions:
        raw = tx.get("datetime") or tx.get("date") or tx.get("timestamp")
        if not raw:
            continue
        parsed = _parse_timestamp(raw)
        if max_dt is None or parsed > max_dt:
            max_dt = parsed
    if max_dt is None:
        return timedelta(0)
    delta = datetime.utcnow() - max_dt
    if delta < _DATE_SHIFT_THRESHOLD:
        return timedelta(0)
    return delta


def verify_signature(body: bytes, signature_header: str | None) -> bool:
    """Validate HMAC-SHA256 signature. Returns True if secret is not configured."""
    if not settings.KNOT_WEBHOOK_SECRET:
        return True
    if not signature_header:
        return False
    expected = hmac.new(
        settings.KNOT_WEBHOOK_SECRET.encode(), body, hashlib.sha256
    ).hexdigest()
    got = signature_header.split("=", 1)[-1].strip()
    return hmac.compare_digest(expected, got)


def _transaction_id(tx: dict[str, Any]) -> str | None:
    value = tx.get("id") or tx.get("external_id")
    return str(value) if value else None


def _transaction_prefix(tx: dict[str, Any]) -> str | None:
    tx_id = _transaction_id(tx)
    return f"knot:{tx_id}:" if tx_id else None


def _product_source_ref(tx: dict[str, Any], product: dict[str, Any], idx: int) -> str:
    tx_id = _transaction_id(tx) or f"unknown-{idx}"
    product_id = product.get("id") or product.get("external_id") or product.get("sku") or idx
    return f"knot:{tx_id}:{product_id}"


def _transaction_source_ref(tx: dict[str, Any]) -> str:
    tx_id = _transaction_id(tx) or "unknown"
    return f"knot:{tx_id}:transaction"


def _merchant_meta(merchant: dict[str, Any] | None, tx: dict[str, Any]) -> tuple[int | None, str]:
    merchant_id = merchant.get("id") if merchant else None
    merchant_name = (
        (merchant or {}).get("name")
        or tx.get("merchant")
        or tx.get("merchant_name")
        or tx.get("store")
        or "Unknown"
    )
    return merchant_id, merchant_name


def _changed(event: models.FoodEvent, *, sku: str | None, merchant: str | None, item_name: str, quantity: float,
             unit_price_cents: int | None, occurred_at: datetime, raw_json: dict[str, Any]) -> bool:
    return any(
        [
            event.sku != sku,
            event.merchant != merchant,
            event.item_name != item_name,
            event.quantity != quantity,
            event.unit_price_cents != unit_price_cents,
            event.occurred_at != occurred_at,
            event.raw_json != raw_json,
        ]
    )


def upsert_knot_account(
    db: Session,
    user: models.User,
    merchant_id: int,
    merchant_name: str | None = None,
    *,
    connection_status: str | None = None,
    sync_cursor: str | None = None,
    last_webhook_at: datetime | None = None,
    last_synced_at: datetime | None = None,
    raw_json: dict[str, Any] | None = None,
) -> models.KnotAccount:
    account = (
        db.query(models.KnotAccount)
        .filter(models.KnotAccount.user_id == user.id, models.KnotAccount.merchant_id == merchant_id)
        .first()
    )
    if account is None:
        account = models.KnotAccount(
            user_id=user.id,
            merchant_id=merchant_id,
            merchant_name=merchant_name,
            connection_status=connection_status or "connected",
            sync_cursor=sync_cursor,
            last_webhook_at=last_webhook_at,
            last_synced_at=last_synced_at,
            raw_json=raw_json or {},
        )
        db.add(account)
        db.flush()
        return account

    if merchant_name:
        account.merchant_name = merchant_name
    if connection_status:
        account.connection_status = connection_status
    if sync_cursor is not None:
        account.sync_cursor = sync_cursor
    if last_webhook_at is not None:
        account.last_webhook_at = last_webhook_at
    if last_synced_at is not None:
        account.last_synced_at = last_synced_at
    if raw_json:
        account.raw_json = {**(account.raw_json or {}), **raw_json}
    db.flush()
    return account


def ingest_transactions(
    db: Session,
    user: models.User,
    transactions: list[dict[str, Any]],
    merchant: dict[str, Any] | None = None,
    *,
    date_shift: timedelta = timedelta(0),
) -> list[models.FoodEvent]:
    """Upsert a list of Knot transactions into FoodEvent rows.

    `date_shift` is added to each transaction's parsed datetime, used to map
    Knot sandbox dates onto a recent window. Pass `timedelta(0)` to disable.

    Returns only the events that were created or materially changed.
    """
    changed_events: list[models.FoodEvent] = []

    for tx in transactions:
        if (tx.get("order_status") or "").upper() in _SKIP_ORDER_STATUSES:
            continue

        merchant_id, merchant_name = _merchant_meta(merchant, tx)
        if merchant_id is not None:
            upsert_knot_account(
                db,
                user,
                merchant_id,
                merchant_name,
                connection_status="connected",
                raw_json={"last_transaction_id": _transaction_id(tx)},
            )

        occurred = _parse_timestamp(tx.get("datetime") or tx.get("date") or tx.get("timestamp")) + date_shift
        products = tx.get("products") or tx.get("line_items") or []
        tx_prefix = _transaction_prefix(tx)

        existing_by_ref: dict[str, models.FoodEvent] = {}
        if tx_prefix:
            existing_rows = (
                db.query(models.FoodEvent)
                .filter(models.FoodEvent.user_id == user.id)
                .filter(models.FoodEvent.source == "knot")
                .filter(models.FoodEvent.source_ref.like(f"{tx_prefix}%"))
                .all()
            )
            existing_by_ref = {row.source_ref or "": row for row in existing_rows}

        seen_refs: set[str] = set()

        def upsert_one(
            source_ref: str,
            *,
            sku: str | None,
            item_name: str,
            quantity: float,
            unit_price_cents: int | None,
            raw_json: dict[str, Any],
        ) -> None:
            seen_refs.add(source_ref)
            event = existing_by_ref.get(source_ref)
            if event is None:
                event = models.FoodEvent(
                    user_id=user.id,
                    source="knot",
                    source_ref=source_ref,
                    sku=sku,
                    merchant=merchant_name,
                    item_name=item_name[:255],
                    quantity=quantity,
                    unit_price_cents=unit_price_cents,
                    occurred_at=occurred,
                    raw_json=raw_json,
                )
                db.add(event)
                db.flush()
                changed_events.append(event)
                existing_by_ref[source_ref] = event
                return

            if not _changed(
                event,
                sku=sku,
                merchant=merchant_name,
                item_name=item_name[:255],
                quantity=quantity,
                unit_price_cents=unit_price_cents,
                occurred_at=occurred,
                raw_json=raw_json,
            ):
                return

            event.sku = sku
            event.merchant = merchant_name
            event.item_name = item_name[:255]
            event.quantity = quantity
            event.unit_price_cents = unit_price_cents
            event.occurred_at = occurred
            event.raw_json = raw_json
            if event.score is not None:
                db.delete(event.score)
                db.flush()
            changed_events.append(event)

        if products:
            for idx, product in enumerate(products):
                price = product.get("price") or {}
                upsert_one(
                    _product_source_ref(tx, product, idx),
                    sku=str(product.get("sku") or product.get("external_id") or "") or None,
                    item_name=(product.get("name") or product.get("description") or "Unknown item"),
                    quantity=float(product.get("quantity") or 1),
                    unit_price_cents=_to_cents(
                        price.get("unit_price") or price.get("total") or product.get("price")
                    ),
                    raw_json={
                        "transaction": tx,
                        "product": product,
                        "merchant": merchant,
                        "scoring_status": "pending",
                    },
                )
        else:
            price = tx.get("price") or {}
            upsert_one(
                _transaction_source_ref(tx),
                sku=None,
                item_name=(tx.get("description") or tx.get("merchant_name") or "Purchase"),
                quantity=1.0,
                unit_price_cents=_to_cents(price.get("total") or tx.get("amount")),
                raw_json={
                    "transaction": tx,
                    "merchant": merchant,
                    "scoring_status": "pending",
                },
            )

        stale_refs = set(existing_by_ref) - seen_refs
        for stale_ref in stale_refs:
            stale_event = existing_by_ref[stale_ref]
            db.delete(stale_event)

    db.commit()
    for event in changed_events:
        db.refresh(event)
    return changed_events


async def sync_transactions_for_merchant(
    db: Session,
    user: models.User,
    merchant_id: int,
    merchant_name: str | None = None,
    *,
    limit: int = 100,
    webhook_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Sync all available pages for one Knot merchant account."""
    now = datetime.utcnow()
    account = upsert_knot_account(
        db,
        user,
        merchant_id,
        merchant_name,
        connection_status="connected",
        last_webhook_at=now,
        raw_json={"last_webhook": webhook_payload or {}},
    )
    db.commit()
    db.refresh(account)

    cursor = account.sync_cursor
    date_shift = _date_shift_for_account(account)
    pages = 0
    total_transactions = 0
    changed_events: list[models.FoodEvent] = []

    while True:
        page = await knot_client.sync_transactions(
            external_user_id=user.clerk_user_id,
            merchant_id=merchant_id,
            cursor=cursor,
            limit=limit,
        )
        page_merchant = page.get("merchant") if isinstance(page.get("merchant"), dict) else None
        page_name = (page_merchant or {}).get("name") or merchant_name
        page_transactions = page.get("transactions") or []
        next_cursor = page.get("next_cursor")

        if pages == 0 and date_shift == timedelta(0) and page_transactions:
            date_shift = _compute_date_shift(page_transactions)

        changed_events.extend(
            ingest_transactions(
                db, user, page_transactions, merchant=page_merchant, date_shift=date_shift
            )
        )
        total_transactions += len(page_transactions)
        pages += 1

        account_raw: dict[str, Any] = {
            "last_sync_limit": limit,
            "last_sync_page_size": len(page_transactions),
            "last_sync_next_cursor": next_cursor,
        }
        if date_shift != timedelta(0):
            account_raw["date_shift_seconds"] = int(date_shift.total_seconds())

        account = upsert_knot_account(
            db,
            user,
            merchant_id,
            page_name,
            connection_status="connected",
            sync_cursor=next_cursor or cursor,
            last_synced_at=datetime.utcnow(),
            raw_json=account_raw,
        )
        db.commit()
        db.refresh(account)

        if not next_cursor or next_cursor == cursor:
            break
        cursor = next_cursor

    return {
        "account": account,
        "events": changed_events,
        "pages": pages,
        "transactions": total_transactions,
    }


async def refresh_updated_transactions(
    db: Session,
    user: models.User,
    merchant_id: int,
    transaction_ids: list[str],
    merchant_name: str | None = None,
    *,
    webhook_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Refresh existing Knot transactions by ID after UPDATED_TRANSACTIONS_AVAILABLE."""
    transactions: list[dict[str, Any]] = []
    for transaction_id in transaction_ids:
        tx = await knot_client.get_transaction_by_id(transaction_id)
        if tx:
            transactions.append(tx)

    existing_account = (
        db.query(models.KnotAccount)
        .filter(models.KnotAccount.user_id == user.id, models.KnotAccount.merchant_id == merchant_id)
        .first()
    )
    date_shift = _date_shift_for_account(existing_account) if existing_account else timedelta(0)

    events = ingest_transactions(
        db,
        user,
        transactions,
        merchant={"id": merchant_id, "name": merchant_name} if merchant_id else None,
        date_shift=date_shift,
    )
    account = upsert_knot_account(
        db,
        user,
        merchant_id,
        merchant_name,
        connection_status="connected",
        last_webhook_at=datetime.utcnow(),
        last_synced_at=datetime.utcnow(),
        raw_json={"last_updated_webhook": webhook_payload or {}, "last_updated_count": len(transaction_ids)},
    )
    db.commit()
    db.refresh(account)
    return {"account": account, "events": events, "transactions": len(transactions)}
