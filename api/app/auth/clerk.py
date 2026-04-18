"""Clerk JWT verification + user upsert.

Verifies session tokens using Clerk's JWKS. Upserts the user into Postgres on
first contact using `clerk_user_id` as the stable identifier.
"""
from __future__ import annotations

import time
from typing import Optional

import httpx
from fastapi import Depends, Header, HTTPException, status
from jose import jwt, jwk
from jose.utils import base64url_decode
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import models
from app.db.session import get_db

settings = get_settings()

_jwks_cache: dict = {"keys": None, "fetched_at": 0}
_JWKS_TTL = 3600


def _get_jwks() -> dict:
    now = time.time()
    if _jwks_cache["keys"] is None or now - _jwks_cache["fetched_at"] > _JWKS_TTL:
        if not settings.CLERK_JWKS_URL:
            raise HTTPException(status_code=500, detail="CLERK_JWKS_URL not configured")
        resp = httpx.get(settings.CLERK_JWKS_URL, timeout=5)
        resp.raise_for_status()
        _jwks_cache["keys"] = resp.json()
        _jwks_cache["fetched_at"] = now
    return _jwks_cache["keys"]


def _verify_clerk_jwt(token: str) -> dict:
    try:
        header = jwt.get_unverified_header(token)
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Malformed token: {e}")

    kid = header.get("kid")
    jwks = _get_jwks()
    key_data = next((k for k in jwks.get("keys", []) if k["kid"] == kid), None)
    if not key_data:
        raise HTTPException(status_code=401, detail="Unknown signing key")

    public_key = jwk.construct(key_data)
    message, encoded_sig = token.rsplit(".", 1)
    sig = base64url_decode(encoded_sig.encode())
    if not public_key.verify(message.encode(), sig):
        raise HTTPException(status_code=401, detail="Invalid signature")

    claims = jwt.get_unverified_claims(token)
    if claims.get("exp", 0) < time.time():
        raise HTTPException(status_code=401, detail="Token expired")
    return claims


def _upsert_user(db: Session, clerk_user_id: str, email: Optional[str], role: str) -> models.User:
    user = db.query(models.User).filter(models.User.clerk_user_id == clerk_user_id).first()
    if user is None:
        user = models.User(
            clerk_user_id=clerk_user_id,
            email=email,
            role=role,
            profile_json={"age": 45, "baseline_A1C": 5.9, "conditions": ["prediabetes"]},
            baseline_premium_cents=settings.DEMO_BASELINE_PREMIUM_CENTS,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        changed = False
        if email and user.email != email:
            user.email = email
            changed = True
        if role and user.role != role:
            user.role = role
            changed = True
        if changed:
            db.commit()
            db.refresh(user)
    return user


async def get_current_user(
    authorization: str | None = Header(default=None),
    x_demo_user: str | None = Header(default=None, alias="X-Demo-User"),
    db: Session = Depends(get_db),
) -> models.User:
    """Resolve current user from a Clerk JWT in Authorization header.

    For easier local dev, an `X-Demo-User: <clerk_user_id>:<role>:<email>` header
    bypasses JWT verification. This is gated on the CLERK_JWKS_URL being empty
    so production deployments cannot use it.
    """
    if not settings.CLERK_JWKS_URL:
        if not x_demo_user:
            raise HTTPException(status_code=401, detail="Set X-Demo-User header for local dev (CLERK_JWKS_URL not configured)")
        parts = x_demo_user.split(":")
        clerk_user_id = parts[0]
        role = parts[1] if len(parts) > 1 else "patient"
        email = parts[2] if len(parts) > 2 else None
        return _upsert_user(db, clerk_user_id, email, role)

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1]
    claims = _verify_clerk_jwt(token)

    clerk_user_id = claims.get("sub")
    if not clerk_user_id:
        raise HTTPException(status_code=401, detail="Token missing sub")

    email = claims.get("email") or claims.get("email_address")
    role = (claims.get("public_metadata") or {}).get("role", "patient")
    return _upsert_user(db, clerk_user_id, email, role)


def require_role(required: str):
    async def _checker(user: models.User = Depends(get_current_user)) -> models.User:
        if user.role != required:
            raise HTTPException(status_code=403, detail=f"Requires role '{required}'")
        return user
    return _checker
