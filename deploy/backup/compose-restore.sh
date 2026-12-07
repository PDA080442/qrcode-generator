#!/bin/sh
# Restore a backup made by compose-backup.sh. Stop the backend before running this.
# Client and server are the same Postgres image, so the dump is restored as-is.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
cd "$ROOT"

: "${BACKUP_DIR:?BACKUP_DIR is required}"
if [ ! -f .env ]; then
  echo "Missing .env in the repository root." >&2
  exit 1
fi

STAMP="${1:-}"
if [ -z "$STAMP" ]; then
  STAMP=$(cat "$BACKUP_DIR/LATEST")
fi
SRC="$BACKUP_DIR/$STAMP"
test -f "$SRC/postgres.dump"
test -f "$SRC/storage.tar.gz"

compose() {
  docker compose \
    --project-directory "$ROOT" \
    --env-file "$ROOT/.env" \
    -f "$ROOT/deploy/docker-compose.yml" \
    "$@"
}

compose exec -T postgres \
  sh -c 'pg_restore --clean --if-exists --no-owner --username="$POSTGRES_USER" --dbname="$POSTGRES_DB"' \
  < "$SRC/postgres.dump"
compose exec -T backend \
  sh -c 'find /var/lib/qr/storage -mindepth 1 -maxdepth 1 -exec rm -rf {} +'
compose exec -T backend tar -C /var/lib/qr/storage -xzf - < "$SRC/storage.tar.gz"
printf '%s\n' "$SRC"
