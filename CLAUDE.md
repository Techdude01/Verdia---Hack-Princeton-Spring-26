# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Metabolic Circuit Breaker** — a hackathon app that ties verified food-purchase data to real-time metabolic risk scoring and dynamic insurance premium pricing. Two dashboards: patient (score gauge + food log) and insurer (cohort heatmap + claims log).

## Commands

### Docker (recommended)
```bash
cp .env.example .env             # Fill in keys, then:
docker compose up --build        # Starts postgres, redis, api, web
docker compose exec api python -m scripts.seed_demo   # Seed 50 patients + 1 insurer
docker compose exec api pytest   # Run tests
```

### Local dev (Windows)
```bash
make api   # uvicorn on :8000 with --reload
make web   # next dev on :3000
make dev   # opens both in separate cmd windows (or run dev.bat)
```

### Database migrations
```bash
# Inside api/ or via docker exec:
alembic upgrade head
alembic revision --autogenerate -m "description"
```

### Endpoints
- API health: `http://localhost:8000/health`
- FastAPI docs: `http://localhost:8000/docs`
- Frontend: `http://localhost:3000`

## Architecture

```
[Clerk Auth] → [Next.js :3000] ←─ WebSocket ─→ [FastAPI :8000 + Socket.IO]
                                                        │
                                       ┌────────────────┼────────────────┐
                                  [KnotAPI]        [Gemini API]     [Rules Engine]
                                                        │
                                               [PostgreSQL] [Redis pub/sub]
```

### Scoring pipeline (triggered by every food event)
1. `POST /patient/food` or Knot webhook → creates `FoodEvent` row
2. Gemini scores the item → `{metabolic_risk_score 0–100, glycemic_impact, reasoning}` stored as `FoodScore`
3. 7-day exp-decay rolling average computed → `UserScore` row with ADA risk band
4. Premium multiplier `0.85 + (score/100)*0.25` applied → `InsuranceCredit` + EDI 835 JSON
5. Redis pub/sub publishes to `user:{id}:score` → Socket.IO fans out `score_update` to connected clients

### Key directories
- `api/app/scoring/` — `pipeline.py` (orchestrator), `rules.py` (pure math), `gemini.py` (LLM + heuristic fallback)
- `api/app/insurance/` — `pricing.py` (premium calc), `edi835.py` (mock remittance generator)
- `api/app/realtime/` — Socket.IO server + Redis subscriber
- `api/app/routers/` — `patient.py`, `insurer.py`, `webhook.py`
- `web/app/(patient)/` and `web/app/(insurer)/` — role-gated Next.js route groups
- `web/lib/` — `api.ts` (useApi hook), `socket.ts` (useSocket hook)

### Auth
- **Production:** Clerk JWTs verified via JWKS. Role (`patient`|`insurer`) stored in `users.role`, synced from `public_metadata.role` on first API call.
- **Local dev fallback:** Set `CLERK_JWKS_URL=""` in `.env`. Backend accepts `X-Demo-User: <id>:<role>:<email>` header; frontend sends it automatically.

### Real-time flow
- Clients connect Socket.IO with `auth: {user_id, role}`.
- Backend publishes scoring results to Redis; Socket.IO server subscribes to `user:*:score` and `cohort:update`.
- Events received by clients: `score_update`, `cohort_member_update`.

### Offline / missing keys
- No Gemini key → heuristic keyword-based scorer runs automatically.
- No Knot credentials → manual food entry and stub session still work for demo.

## Tech Stack

| Layer | Tech |
|-------|------|
| Frontend | Next.js 15 (App Router), React 19, TypeScript, TailwindCSS, Recharts, Clerk |
| Backend | FastAPI, python-socketio, SQLAlchemy 2, Alembic |
| AI | Google Gemini `gemini-2.5-flash` with JSON structured output |
| Data | PostgreSQL 16, Redis 7 |
| Transaction ingestion | KnotAPI sandbox (Transaction Link) |
| Auth | Clerk + JWKS JWT verification |

## Environment Variables (see `.env.example`)

Critical vars: `DATABASE_URL`, `REDIS_URL`, `GEMINI_API_KEY`, `CLERK_SECRET_KEY`, `CLERK_JWKS_URL`, `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`, `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_WS_URL`. Leave Clerk vars empty for local dev fallback.

## Demo Day

```bash
ngrok http 3000                             # Share as demo link
ngrok http 8000 --domain=<custom-domain>   # Set as Knot webhook base + /webhook/knot
docker compose exec api python -m scripts.seed_demo
```
