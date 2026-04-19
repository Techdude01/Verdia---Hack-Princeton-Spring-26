"""Sync Redis client singleton for pipeline publishes.

Kept sync (not async) because the scoring pipeline runs inside request
handlers and the publish is fire-and-forget. The separate async client in
realtime/socketio_server.py handles the subscriber side.
"""
from __future__ import annotations

import logging
from typing import Optional

import redis

from app.config import get_settings

log = logging.getLogger(__name__)
_client: Optional[redis.Redis] = None
_disabled: bool = False


def get_redis() -> Optional[redis.Redis]:
    global _client, _disabled
    if _disabled:
        return None
    if _client is None:
        try:
            settings = get_settings()
            if not (settings.REDIS_URL or "").strip():
                _disabled = True
                return None
            _client = redis.from_url(settings.REDIS_URL, decode_responses=True)
            _client.ping()
        except Exception as e:
            log.warning("Redis unavailable: %s", e)
            _client = None
    return _client
