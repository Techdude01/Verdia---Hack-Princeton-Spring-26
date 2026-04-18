@echo off
start "GlycoBridge API" cmd /k "cd /d %~dp0api && python -m uvicorn app.main:socket_app --reload --host 0.0.0.0 --port 8000 --env-file ../.env"
start "GlycoBridge Web" cmd /k "cd /d %~dp0web && npm run dev"
