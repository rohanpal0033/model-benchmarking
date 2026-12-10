#!/bin/sh
set -e

echo "Applying database migrations..."
alembic upgrade head || {
    echo "Alembic migration failed or already handled, continuing..."
}

echo "Starting FastAPI server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
