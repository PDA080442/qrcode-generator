#!/bin/sh
# Bring up the on-prem stack from the repository root.
# With no arguments this is `up --build`. Extra arguments go to docker compose.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$ROOT"

if [ ! -f .env ]; then
  echo "Copy deploy/.env.example to .env in the repository root." >&2
  echo "Set DJANGO_SECRET_KEY and POSTGRES_PASSWORD before starting." >&2
  exit 1
fi

if [ "$#" -eq 0 ]; then
  set -- up --build
fi

exec docker compose \
  --project-directory "$ROOT" \
  --env-file "$ROOT/.env" \
  -f "$ROOT/deploy/docker-compose.yml" \
  "$@"
