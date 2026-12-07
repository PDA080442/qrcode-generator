#!/bin/sh
# Dump Postgres and the storage volume of a running Compose project.
# The database password stays inside the container environment.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
cd "$ROOT"

: "${BACKUP_DIR:?BACKUP_DIR is required}"
if [ ! -f .env ]; then
  echo "Missing .env in the repository root." >&2
  exit 1
fi

STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT="$BACKUP_DIR/$STAMP"
mkdir -p "$OUT"

compose() {
  docker compose \
    --project-directory "$ROOT" \
    --env-file "$ROOT/.env" \
    -f "$ROOT/deploy/docker-compose.yml" \
    "$@"
}

compose exec -T postgres \
  sh -c 'pg_dump --format=custom --no-owner --username="$POSTGRES_USER" "$POSTGRES_DB"' \
  > "$OUT/postgres.dump"
compose exec -T backend tar -C /var/lib/qr/storage -czf - . > "$OUT/storage.tar.gz"
printf 'stamp=%s\n' "$STAMP" > "$OUT/manifest.txt"
printf '%s\n' "$STAMP" > "$BACKUP_DIR/LATEST"
printf '%s\n' "$OUT"
