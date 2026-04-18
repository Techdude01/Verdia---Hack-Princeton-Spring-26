"""FastAPI app + Socket.IO mount.

Exports `socket_app` — the ASGI app including both FastAPI routes and the
Socket.IO server. Uvicorn should launch `app.main:socket_app`.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.realtime.socketio_server import sio, start_pubsub, stop_pubsub
from app.routers import patient, insurer, webhook

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await start_pubsub()
    try:
        yield
    finally:
        await stop_pubsub()


app = FastAPI(title="Metabolic Circuit Breaker API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


app.include_router(patient.router)
app.include_router(insurer.router)
app.include_router(webhook.router)

socket_app = socketio.ASGIApp(sio, other_asgi_app=app, socketio_path="/socket.io")
