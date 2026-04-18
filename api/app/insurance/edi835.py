"""Mock EDI 835 remittance-advice generator.

Returns a JSON structure that mirrors the semantics of an 835 transaction:
- ISA/GS envelope (header metadata)
- BPR payment summary
- CLP claim loop for the preventive-care credit
- CAS adjustments referencing CPT code S9445 (patient education, individual) as
  a plausible preventive-care code for lifestyle intervention.

This is NOT a byte-accurate X12 835 — it's a readable JSON payload that judges
can inspect and believe at a glance.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from app.db import models


def generate(
    user: models.User,
    rolling_score: float,
    risk_band: str,
    credit_cents: int,
    adjusted_premium_cents: int,
    period_start: datetime,
    period_end: datetime,
) -> dict:
    control_number = uuid.uuid4().hex[:10].upper()
    return {
        "transaction_type": "835",
        "interchange_control_number": control_number,
        "envelope": {
            "sender_id": "MCB-PAYER-001",
            "receiver_id": f"MEMBER-{user.id:08d}",
            "date": datetime.utcnow().strftime("%Y%m%d"),
            "time": datetime.utcnow().strftime("%H%M"),
        },
        "payment": {
            "method": "ACH",
            "amount_cents": credit_cents,
            "effective_date": period_start.strftime("%Y-%m-%d"),
            "direction": "credit_to_member" if credit_cents >= 0 else "debit_to_member",
        },
        "claim": {
            "claim_id": f"MCB-{control_number}",
            "status_code": "1",  # primary
            "total_charge_cents": user.baseline_premium_cents,
            "total_paid_cents": adjusted_premium_cents,
            "patient_responsibility_cents": max(0, adjusted_premium_cents),
            "cpt": {
                "code": "S9445",
                "description": "Patient education, not otherwise classified, non-physician provider, individual, per session",
            },
            "adjustments": [
                {
                    "group_code": "CO",
                    "reason_code": "45",
                    "description": "Metabolic Circuit Breaker preventive-care credit",
                    "amount_cents": credit_cents,
                }
            ],
        },
        "metabolic_context": {
            "rolling_score": round(rolling_score, 2),
            "risk_band": risk_band,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
        },
    }
