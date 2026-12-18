#!/usr/bin/env bash
# Back up the whole Docker database (teacher accounts + content) to backups/.
# Run it in the project folder on the server, e.g. every night from cron.
#
# Restore a backup with:
#   docker compose exec -T postgres pg_restore -U <user> -d <db> --clean < backups/<file>.dump
set -euo pipefail

set -a
. ./.env
set +a

mkdir -p backups
backup_file="backups/myschool-$(date +%Y%m%d-%H%M).dump"
docker compose exec -T postgres pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom > "$backup_file"
echo "Saved $backup_file"
