"""Webhook router — Knot transaction events."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import models
from app.db.session import get_db
from app.ingestion import webhooks as ingest
from app.redis_client import get_redis
from app.scoring import pipeline

log = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook", tags=["webhook"])


@router.post("/knot")
async def knot_webhook(
    request: Request,
    x_knot_signature: str | None = Header(default=None, alias="X-Knot-Signature"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    body = await request.body()
    if not ingest.verify_signature(body, x_knot_signature):
        raise HTTPException(status_code=401, detail="Bad signature")

    payload = await request.json()
    event_type = payload.get("event") or payload.get("type") or ""
    external_user_id = (
        payload.get("external_user_id")
        or payload.get("user_id")
        or (payload.get("data") or {}).get("external_user_id")
    )
    merchant = payload.get("merchant") or (payload.get("data") or {}).get("merchant") or {}
    merchant_id = merchant.get("id") if isinstance(merchant, dict) else None
    merchant_name = merchant.get("name") if isinstance(merchant, dict) else None
    transactions = payload.get("transactions") or (payload.get("data") or {}).get("transactions") or []
    updated = payload.get("updated") or (payload.get("data") or {}).get("updated") or []
    log.info(
        "Knot webhook event=%s user=%s merchant_id=%s tx_count=%d updated_count=%d",
        event_type,
        external_user_id,
        merchant_id,
        len(transactions),
        len(updated),
    )

    if not external_user_id:
        return {"ok": True, "ignored": "no external_user_id"}

    user = db.query(models.User).filter(models.User.clerk_user_id == external_user_id).first()
    if not user:
        return {"ok": True, "ignored": "unknown user"}

    if event_type == "NEW_TRANSACTIONS_AVAILABLE" and merchant_id is not None:
        result = await ingest.sync_transactions_for_merchant(
            db,
            user,
            merchant_id=merchant_id,
            merchant_name=merchant_name,
            webhook_payload=payload,
        )
        events = result["events"]
    elif event_type == "UPDATED_TRANSACTIONS_AVAILABLE" and merchant_id is not None:
        result = await ingest.refresh_updated_transactions(
            db,
            user,
            merchant_id=merchant_id,
            merchant_name=merchant_name,
            transaction_ids=[str(item.get("id")) for item in updated if item.get("id")],
            webhook_payload=payload,
        )
        events = result["events"]
    else:
        events = ingest.ingest_transactions(
            db,
            user,
            transactions,
            merchant=merchant if isinstance(merchant, dict) else None,
        )

    r = get_redis()
    summaries = []
    for event in events:
        summary = pipeline.process_food_event(db, event)
        summaries.append(summary)
        if r is not None:
            pipeline.publish_score_update(r, user.id, summary)

    return {"ok": True, "ingested": len(events), "summaries": summaries}
