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
_clerk_user_cache: dict[str, dict] = {}
_user_id_cache: dict[str, dict] = {}
_JWKS_TTL = 3600
_CLERK_USER_TTL = 300
_USER_ID_CACHE_TTL = 60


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


def _cached_user_id(clerk_user_id: str, email: Optional[str], role: str) -> int | None:
    """Return cached User PK when the email/role have not drifted."""
    entry = _user_id_cache.get(clerk_user_id)
    if entry is None:
        return None
    if time.time() - entry["fetched_at"] > _USER_ID_CACHE_TTL:
        _user_id_cache.pop(clerk_user_id, None)
        return None
    if email and entry.get("email") != email:
        return None
    if role and entry.get("role") != role:
        return None
    return entry["user_id"]


def _remember_user(user: models.User) -> None:
    _user_id_cache[user.clerk_user_id] = {
        "user_id": user.id,
        "email": user.email,
        "role": user.role,
        "fetched_at": time.time(),
    }


def _upsert_user(db: Session, clerk_user_id: str, email: Optional[str], role: str) -> models.User:
    cached_id = _cached_user_id(clerk_user_id, email, role)
    if cached_id is not None:
        cached_user = db.get(models.User, cached_id)
        if cached_user is not None:
            return cached_user

    user = db.query(models.User).filter(models.User.clerk_user_id == clerk_user_id).first()
    if user is None:
        user = models.User(
            clerk_user_id=clerk_user_id,
            email=email,
            role=role,
            profile_json={"age": None, "baseline_A1C": None, "conditions": []},
            baseline_premium_cents=settings.DEMO_BASELINE_PREMIUM_CENTS,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        _remember_user(user)
        return user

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
    _remember_user(user)
    return user


def _get_cached_clerk_user(clerk_user_id: str) -> dict | None:
    cached = _clerk_user_cache.get(clerk_user_id)
    if not cached:
        return None
    if time.time() - cached["fetched_at"] > _CLERK_USER_TTL:
        _clerk_user_cache.pop(clerk_user_id, None)
        return None
    return cached["data"]


def _cache_clerk_user(clerk_user_id: str, data: dict) -> dict:
    _clerk_user_cache[clerk_user_id] = {"fetched_at": time.time(), "data": data}
    return data


def _fetch_clerk_user(clerk_user_id: str) -> dict:
    if not settings.CLERK_SECRET_KEY:
        raise HTTPException(
            status_code=500,
            detail="CLERK_SECRET_KEY not configured for Clerk user lookup",
        )

    cached = _get_cached_clerk_user(clerk_user_id)
    if cached is not None:
        return cached

    resp = httpx.get(
        f"https://api.clerk.com/v1/users/{clerk_user_id}",
        headers={"Authorization": f"Bearer {settings.CLERK_SECRET_KEY}"},
        timeout=5,
    )
    resp.raise_for_status()
    return _cache_clerk_user(clerk_user_id, resp.json())


def _extract_role_from_clerk_user(clerk_user: dict) -> str:
    public_metadata = clerk_user.get("public_metadata") or {}
    role = public_metadata.get("role")
    if isinstance(role, str) and role:
        return role
    return "patient"


def _extract_email_from_clerk_user(clerk_user: dict) -> Optional[str]:
    email_addresses = clerk_user.get("email_addresses") or []
    for entry in email_addresses:
        email = entry.get("email_address")
        if isinstance(email, str) and email:
            return email
    return None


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
    public_metadata = claims.get("public_metadata") or {}
    role = public_metadata.get("role") if isinstance(public_metadata, dict) else None
    if not isinstance(role, str) or not role:
        clerk_user = _fetch_clerk_user(clerk_user_id)
        email = email or _extract_email_from_clerk_user(clerk_user)
        role = _extract_role_from_clerk_user(clerk_user)
    return _upsert_user(db, clerk_user_id, email, role)


def require_role(required: str):
    async def _checker(user: models.User = Depends(get_current_user)) -> models.User:
        if user.role != required:
            raise HTTPException(status_code=403, detail=f"Requires role '{required}'")
        return user
    return _checker
