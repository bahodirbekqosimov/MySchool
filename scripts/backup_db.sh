#!/usr/bin/env bash
# Back up the whole Docker database (teacher accounts + content) to backups/.
# Run it in the project folder on the server, e.g. every night from cron.
#
# Restore a backup with:
#   docker compose exec -T postgres pg_restore -U <user> -d <db> --clean < backups/<file>.dump
# Another settings file than .env: ENV_FILE=path/to/file scripts/backup_db.sh
set -euo pipefail

ENV_FILE="${ENV_FILE:-.env}"

mkdir -p backups
backup_file="backups/myschool-$(date +%Y%m%d-%H%M).dump"
# Runs inside the postgres container with its own POSTGRES_USER / POSTGRES_DB.
docker compose --env-file "$ENV_FILE" exec -T postgres \
    sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > "$backup_file"
echo "Saved $backup_file"
