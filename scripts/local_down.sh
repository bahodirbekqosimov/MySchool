#!/usr/bin/env bash
# Stop the local test backend started by scripts/local_up.sh. The data is kept.
set -euo pipefail

docker compose --env-file local.env -p myschool-local down
