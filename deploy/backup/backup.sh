#!/bin/sh
# Dump PostgreSQL and the local object-storage directory.
# Passwords come from the environment, never from argv.
set -eu

: "${BACKUP_DIR:?BACKUP_DIR is required}"
: "${STORAGE_LOCAL_ROOT:?STORAGE_LOCAL_ROOT is required}"
: "${POSTGRES_DB:?POSTGRES_DB is required}"
: "${POSTGRES_USER:?POSTGRES_USER is required}"
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
: "${POSTGRES_HOST:?POSTGRES_HOST is required}"

POSTGRES_PORT="${POSTGRES_PORT:-5432}"
BACKUP_RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-7}"

STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT="$BACKUP_DIR/$STAMP"
mkdir -p "$OUT" "$STORAGE_LOCAL_ROOT"

export PGPASSWORD="$POSTGRES_PASSWORD"
pg_dump \
  --format=custom \
  --no-owner \
  --file="$OUT/postgres.dump" \
  --host="$POSTGRES_HOST" \
  --port="$POSTGRES_PORT" \
  --username="$POSTGRES_USER" \
  "$POSTGRES_DB"
unset PGPASSWORD

tar -C "$STORAGE_LOCAL_ROOT" -czf "$OUT/storage.tar.gz" .
printf 'stamp=%s\n' "$STAMP" > "$OUT/manifest.txt"
printf '%s\n' "$STAMP" > "$BACKUP_DIR/LATEST"

if [ "$BACKUP_RETENTION_DAYS" -gt 0 ]; then
  find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -mtime +"$BACKUP_RETENTION_DAYS" -exec rm -rf {} +
fi
