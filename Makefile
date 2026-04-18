.PHONY: api web dev

api:
	cd api && uvicorn app.main:socket_app --reload --host 0.0.0.0 --port 8000 --env-file ../.env

web:
	cd web && npm run dev

dev:
	start "GlycoBridge API" cmd /k "cd api && uvicorn app.main:socket_app --reload --host 0.0.0.0 --port 8000 --env-file ../.env"
	start "GlycoBridge Web" cmd /k "cd web && npm run dev"
