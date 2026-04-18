# Metabolic Circuit Breaker

Verified food purchases → K2 Think agent-scored metabolic risk → dynamic insurance pricing.
Prevents the expensive progression **T2D → ESRD** by replacing static wellness
discounts with real-time, verified metabolic risk pricing.

Two dashboards, one system:
- **Patient** — score gauge, food log with K2 Think reasoning, premium-savings card.
- **Insurer** — cohort risk distribution, projected claims savings, 835 remittance log.

## Stack

| Layer      | Choice |
|------------|-------|
| Frontend   | Next.js 15 (App Router), TailwindCSS, Recharts, Clerk, socket.io-client |
| Backend    | FastAPI + python-socketio, SQLAlchemy 2, Alembic |
| AI         | K2 Think V2 ReAct agent + Tavily search + heuristic fallback |
| Data       | PostgreSQL 16, Redis 7 |
| Ingestion  | KnotAPI sandbox (Transaction Link) |
| Deploy     | Docker Compose + ngrok |

## Quickstart

```bash
cp .env.example .env
# set DATABASE_URL to your Supabase Postgres URL (sslmode=require)
# optional: set REDIS_URL to Upstash/Redis Cloud for realtime fanout
docker compose up --build   # api + web (cloud storage)
```

If you want fully local storage for development, use the local profile:

```bash
docker compose --profile local up --build  # postgres + redis + api + web
```

- Web: http://localhost:3000
- API: http://localhost:8000  (health at `/health`, docs at `/docs`)

Seed demo cohort (~50 patients + 1 insurer, varied histories):

```bash
docker compose exec api python -m scripts.seed_demo
```

Seed Knot-style demo users with many transaction examples:

```bash
docker compose exec api python -m scripts.seed_knot_demo
```

### Required env vars

| Var | Notes |
|-----|-------|
| `K2THINK_API_KEY` | Without it the scorer falls back to a keyword heuristic so the demo still works offline. |
| `TAVILY_API_KEY` | Optional but recommended for branded or ambiguous products that benefit from real-time lookup. |
| `DATABASE_URL` | Required. Use your Supabase Postgres connection string with `sslmode=require`. |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` / `CLERK_SECRET_KEY` / `CLERK_JWKS_URL` | Required for real auth. |
| `KNOT_CLIENT_ID` / `KNOT_SECRET` / `KNOT_WEBHOOK_SECRET` | Sandbox creds. Without them, `POST /patient/knot/session` returns a stub and the demo uses manual food entry. |
| `REDIS_URL` | Optional. If empty, realtime websocket fanout is disabled but core scoring/storage still works. |

### Supabase notes

- In Supabase dashboard, copy your Postgres connection string and convert prefix to `postgresql+psycopg://`.
- Keep `?sslmode=require` in the URL.
- Run app migrations against Supabase by starting API once (`alembic upgrade head` runs on startup).

### Role assignment

Set a user's `public_metadata.role` in Clerk to `"patient"` or `"insurer"` (via Clerk
Dashboard, or the backend SDK). The backend mirrors this into the `users` table on first
API call.

### Expose webhook + frontend via ngrok (demo day)

```bash
ngrok http 3000               # share this URL as the demo link
# in another pane, for Knot webhooks:
ngrok http 8000 --domain=...  # point Knot's dashboard webhook URL here + /webhook/knot
```

### Knot sandbox local dev

- Transaction Link test login: `user_good_transactions` / `pass_good`
- If Knot webhooks cannot reach your laptop yet, the frontend now triggers a backend sync immediately after successful Knot authentication.
- For full webhook-based syncs, expose the API with ngrok and set Knot's webhook to `/webhook/knot` on the API service, or `/api/knot-webhook` on the Next.js app proxy.

## Tests

```bash
docker compose exec api pytest
```

Covers: rolling-score math, ADA banding, premium multiplier, 835 schema.

## Demo script

1. `docker compose up --build` → wait for migrations.
2. `docker compose exec api python -m scripts.seed_demo` → populate cohort.
3. Open http://localhost:3000 → sign in as the **patient** user.
4. `Link purchases via Knot` (or log a food manually via the form).
5. Score gauge animates via WebSocket → premium card updates live.
6. Switch to **insurer** account → cohort heatmap, MLR chart, projected savings, 835 log.
7. Back to patient, add "Coke 12-pack" → watch score rise, premium adjust upward live.

## Architecture

```
  [Clerk Auth]
       |
  [Next.js Frontend]  ← WebSocket →  [FastAPI + Socket.IO]
                                          |
                         +----------------+----------------+
                         |                |                |
                    [KnotAPI]     [K2 Think + Tavily]   [Rules engine]
                                          |
                                  [PostgreSQL]  [Redis pub/sub]
```

Scoring pipeline:
1. Food event ingested (Knot webhook or manual POST).
2. K2 Think agent scores each item with a Think → Act → Observe loop → `{score, glycemic_impact, reasoning}`.
3. Rules engine recomputes rolling 7-day score (exp-decay weighted) + ADA risk band.
4. Pricing engine writes an `insurance_credits` row + a mock 835 remittance JSON.
5. Redis pub/sub → Socket.IO fans out to patient + insurer dashboards.

## Roadmap (not built; pitch only)

- Edge CV verification of consumption (smart-bin)
- ZK proof of healthy compliance
- Vector DB for nutrition-embedding generalization
- React Native mobile app
- Real EDI 835 transmission to clearinghouses
