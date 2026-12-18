#!/usr/bin/env bash
# Start the whole backend locally in Docker (on this computer) for testing.
# The first run creates local.env with random secrets (local only, never for the server)
# and loads the book content. API docs: http://localhost:8088/api/v1/docs
# Stop it with scripts/local_down.sh; the data stays for the next start.
set -euo pipefail

ENV_FILE="local.env"
PROJECT="myschool-local"
PORT="8088"

if [ ! -f "$ENV_FILE" ]; then
    umask 077
    cat > "$ENV_FILE" <<EOF
POSTGRES_USER=myschool
POSTGRES_PASSWORD=$(openssl rand -hex 24)
POSTGRES_DB=myschool
JWT_SECRET=$(openssl rand -hex 32)
MEDIA_SECRET=$(openssl rand -hex 32)
MEDIA_DIR=./media
HTTP_PORT=$PORT
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
MEDIA_BASE_URL=http://localhost:$PORT
DOCS_ENABLED=true
WEB_CONCURRENCY=2
EOF
    echo "Created $ENV_FILE (local test settings)"
fi

compose=(docker compose --env-file "$ENV_FILE" -p "$PROJECT")
"${compose[@]}" up -d --build --wait

# Count rows inside the postgres container (it knows its own user and database name).
count_rows() {
    "${compose[@]}" exec -T postgres sh -c \
        "psql -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -Atc 'select count(*) from $1'"
}

if [ "$(count_rows books)" = "0" ]; then
    COMPOSE_PROJECT_NAME="$PROJECT" ENV_FILE="$ENV_FILE" scripts/restore_content.sh
fi

echo
echo "Backend is running locally: http://localhost:$PORT/api/v1/docs"
if [ "$(count_rows users)" = "0" ]; then
    echo "Create your admin account (it asks for a password):"
    echo "  docker compose --env-file $ENV_FILE -p $PROJECT exec api python -m app.cli create-admin admin \"Your Name\""
fi
