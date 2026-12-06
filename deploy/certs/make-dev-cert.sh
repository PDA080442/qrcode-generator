#!/bin/sh
# Development certificate for the host in APEX_HOST. Not for production.
set -eu
: "${APEX_HOST:?APEX_HOST is required}"
OUT="${1:-deploy/certs}"
case "$APEX_HOST" in
  *[!A-Za-z0-9.-]*) echo "APEX_HOST contains unsupported characters" >&2; exit 1 ;;
esac
mkdir -p "$OUT"
openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout "$OUT/privkey.pem" \
  -out "$OUT/fullchain.pem" \
  -days 30 \
  -subj "/CN=${APEX_HOST}"
echo "Wrote a 30-day certificate for ${APEX_HOST} in ${OUT}"
