#!/usr/bin/env bash
# Load book content made by scripts/export_content.sh into the running Docker database.
# Old content is replaced; teacher accounts stay as they are.
# Run it in the project folder on the server, after `docker compose up -d`.
#
# Usage: scripts/restore_content.sh [dump file]
# Another settings file than .env: ENV_FILE=path/to/file scripts/restore_content.sh
set -euo pipefail

DUMP_FILE="${1:-deploy_bundle/content.dump}"
ENV_FILE="${ENV_FILE:-.env}"
if [ ! -f "$DUMP_FILE" ]; then
    echo "Dump file not found: $DUMP_FILE" >&2
    exit 1
fi

# Read POSTGRES_USER / POSTGRES_DB from the settings file.
set -a
. "$ENV_FILE"
set +a
compose=(docker compose --env-file "$ENV_FILE")

# Empty the content tables first, so the restore can run again without duplicates.
"${compose[@]}" exec -T postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -c \
    "TRUNCATE lessons, exercise_tracks, answers, exercises, sections, videos, tracks, units, books RESTART IDENTITY CASCADE;"

"${compose[@]}" exec -T postgres pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
    --data-only --disable-triggers --single-transaction --no-owner < "$DUMP_FILE"

# Drop cached API responses so the new content shows up at once.
"${compose[@]}" exec -T redis sh -c "redis-cli --scan --pattern 'content:*' | xargs -r redis-cli del" > /dev/null

echo "Content restored from $DUMP_FILE"
