#!/bin/sh
# Start script of the API container: bring the database schema up to date, then start Uvicorn.
set -e

alembic upgrade head

# --forwarded-allow-ips: trust X-Forwarded-* headers from nginx (the only way in).
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 \
    --proxy-headers --forwarded-allow-ips="*" \
    --workers "${WEB_CONCURRENCY:-2}"
