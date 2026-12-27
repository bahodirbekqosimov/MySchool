#!/usr/bin/env bash
# Export the imported book content (books, tracks, answers, lessons ...) from the local
# database into deploy_bundle/content.dump. Teacher accounts are NOT exported.
# Load it on the server with scripts/restore_content.sh.
#
# Usage: scripts/export_content.sh [database URL]
set -euo pipefail

DATABASE_URL="${1:-postgresql://myschool@localhost:5433/myschool}"
OUT_DIR="deploy_bundle"
CONTENT_TABLES=(books units sections exercises answers tracks exercise_tracks videos lessons pages resources)

table_args=()
for table in "${CONTENT_TABLES[@]}"; do
    table_args+=("--table=public.${table}")
done

mkdir -p "$OUT_DIR"
pg_dump "$DATABASE_URL" --data-only --format=custom --no-owner "${table_args[@]}" \
    --file="$OUT_DIR/content.dump"
echo "Saved $OUT_DIR/content.dump ($(du -h "$OUT_DIR/content.dump" | cut -f1))"
