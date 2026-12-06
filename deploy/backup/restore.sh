#!/bin/sh
# Restore a backup created by backup.sh. Stop the application before running this.
set -eu

: "${BACKUP_DIR:?BACKUP_DIR is required}"
: "${STORAGE_LOCAL_ROOT:?STORAGE_LOCAL_ROOT is required}"
: "${POSTGRES_DB:?POSTGRES_DB is required}"
: "${POSTGRES_USER:?POSTGRES_USER is required}"
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
: "${POSTGRES_HOST:?POSTGRES_HOST is required}"

POSTGRES_PORT="${POSTGRES_PORT:-5432}"
STAMP="${1:-}"
if [ -z "$STAMP" ]; then
  STAMP=$(cat "$BACKUP_DIR/LATEST")
fi

SRC="$BACKUP_DIR/$STAMP"
test -f "$SRC/postgres.dump"
test -f "$SRC/storage.tar.gz"
mkdir -p "$STORAGE_LOCAL_ROOT"

export PGPASSWORD="$POSTGRES_PASSWORD"
pg_restore \
  --clean \
  --if-exists \
  --no-owner \
  --exit-on-error \
  --host="$POSTGRES_HOST" \
  --port="$POSTGRES_PORT" \
  --username="$POSTGRES_USER" \
  --dbname="$POSTGRES_DB" \
  "$SRC/postgres.dump"
unset PGPASSWORD

find "$STORAGE_LOCAL_ROOT" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
tar -xzf "$SRC/storage.tar.gz" -C "$STORAGE_LOCAL_ROOT"
