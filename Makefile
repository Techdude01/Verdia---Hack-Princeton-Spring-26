.PHONY: api web web-npm web-bun dev dev-npm dev-bun

api:
	cd api && uvicorn app.main:socket_app --reload --host 0.0.0.0 --port 8000 --env-file ../.env

web: web-bun

web-npm:
	cd web && npm run dev

web-bun:
	cd web && bun run dev

dev: dev-bun

dev-npm:
	start "Verdia API" cmd /k "cd api && uvicorn app.main:socket_app --reload --host 0.0.0.0 --port 8000 --env-file ../.env"
	start "Verdia Web" cmd /k "cd web && npm run dev"

dev-bun:
	start "Verdia API" cmd /k "cd api && uvicorn app.main:socket_app --reload --host 0.0.0.0 --port 8000 --env-file ../.env"
	start "Verdia Web" cmd /k "cd web && bun run dev"
