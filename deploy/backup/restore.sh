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

# A pg_dump newer than the server writes SET transaction_timeout (PostgreSQL 17+).
# PostgreSQL 16 rejects that parameter, so it is removed before the script runs.
workdir=$(mktemp -d)
trap 'rm -rf "$workdir"' EXIT INT TERM
pg_restore \
  --clean \
  --if-exists \
  --no-owner \
  --file="$workdir/restore.sql" \
  "$SRC/postgres.dump"
grep -v -E '^SET transaction_timeout ' "$workdir/restore.sql" > "$workdir/restore.filtered.sql"

export PGPASSWORD="$POSTGRES_PASSWORD"
psql \
  --set ON_ERROR_STOP=1 \
  --host="$POSTGRES_HOST" \
  --port="$POSTGRES_PORT" \
  --username="$POSTGRES_USER" \
  --dbname="$POSTGRES_DB" \
  --file="$workdir/restore.filtered.sql"
unset PGPASSWORD

find "$STORAGE_LOCAL_ROOT" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
tar -xzf "$SRC/storage.tar.gz" -C "$STORAGE_LOCAL_ROOT"
