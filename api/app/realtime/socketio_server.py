"""Socket.IO server + Redis pub/sub fan-out.

Clients join rooms keyed by user_id (`user:{id}`). When the scoring pipeline
publishes to Redis channel `user:{id}:score`, we fan it out to the matching
room. Insurers join a shared `cohort` room for cohort-level updates.
"""
from __future__ import annotations

import asyncio
import json
import logging

import redis.asyncio as redis_async
import socketio

from app.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()

sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")


@sio.event
async def connect(sid, environ, auth):
    user_id = (auth or {}).get("user_id") if auth else None
    role = (auth or {}).get("role") if auth else "patient"
    if user_id is not None:
        await sio.enter_room(sid, f"user:{user_id}")
        log.info("sid=%s joined user:%s", sid, user_id)
    if role == "insurer":
        await sio.enter_room(sid, "cohort")
        log.info("sid=%s joined cohort room", sid)
    await sio.emit("hello", {"ok": True}, to=sid)


@sio.event
async def disconnect(sid):
    log.info("sid=%s disconnected", sid)


_pubsub_task: asyncio.Task | None = None


async def _pubsub_loop() -> None:
    client = redis_async.from_url(settings.REDIS_URL, decode_responses=True)
    pubsub = client.pubsub()
    await pubsub.psubscribe("user:*:score", "cohort:update")
    log.info("Subscribed to Redis pattern channels")
    async for message in pubsub.listen():
        if message is None or message.get("type") not in ("pmessage", "message"):
            continue
        channel = message.get("channel", "")
        try:
            payload = json.loads(message["data"])
        except Exception:
            log.exception("Bad pubsub payload")
            continue
        if channel.startswith("user:") and channel.endswith(":score"):
            user_id = channel.split(":")[1]
            await sio.emit("score_update", payload, room=f"user:{user_id}")
            # also propagate to insurers
            await sio.emit("cohort_member_update", {"user_id": int(user_id), **payload}, room="cohort")
        elif channel == "cohort:update":
            await sio.emit("cohort_update", payload, room="cohort")


async def start_pubsub() -> None:
    global _pubsub_task
    if _pubsub_task is None or _pubsub_task.done():
        if not settings.REDIS_URL:
            log.warning("REDIS_URL is empty; realtime pub/sub disabled")
            return
        _pubsub_task = asyncio.create_task(_pubsub_loop())
        # Fail fast on connection errors instead of crashing app startup.
        await asyncio.sleep(0)
        if _pubsub_task.done() and _pubsub_task.exception() is not None:
            log.warning("Redis pub/sub unavailable; realtime pub/sub disabled: %s", _pubsub_task.exception())
            _pubsub_task = None


async def stop_pubsub() -> None:
    global _pubsub_task
    if _pubsub_task and not _pubsub_task.done():
        _pubsub_task.cancel()
