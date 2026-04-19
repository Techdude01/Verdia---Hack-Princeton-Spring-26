@echo off
start "Verdia API" cmd /k "cd /d %~dp0api && python -m uvicorn app.main:socket_app --reload --host 0.0.0.0 --port 8000 --env-file ../.env"
if /I "%~1"=="npm" (
  start "Verdia Web" cmd /k "cd /d %~dp0web && npm run dev"
) else (
  start "Verdia Web" cmd /k "cd /d %~dp0web && bun run dev"
)
