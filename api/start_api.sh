#!/bin/sh
set -eu

alembic -c api/alembic.ini upgrade head
exec uvicorn app.main:app --app-dir api --host 0.0.0.0 --port "${PORT:-8001}"
