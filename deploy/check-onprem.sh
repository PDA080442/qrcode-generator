#!/bin/sh
# Static check of the on-prem package. It does not start containers or call the network.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$ROOT"

test -f deploy/docker-compose.yml
test -f deploy/docker-compose.staging.yml
test -f deploy/docker-compose.production.yml
test -f deploy/.env.example
test -f deploy/up.sh
test -f deploy/backup/backup.sh
test -f deploy/backup/restore.sh
test -f deploy/backup/compose-backup.sh
test -f deploy/backup/compose-restore.sh
test -f docs/self-host.md
test -f docs/legal/self-host.md
test -f LICENSE

for name in postgres backend nginx redis celery; do
  grep -q "^  ${name}:" deploy/docker-compose.yml
done
grep -q "^  pgdata:" deploy/docker-compose.yml
grep -q "^  storage:" deploy/docker-compose.yml
grep -q "^  logs:" deploy/docker-compose.yml

example=deploy/.env.example
for key in \
  PUBLIC_SIGNUP \
  ANALYTICS_COLLECTION \
  PAYMENTS_ENABLED \
  SITE_COUNTERS \
  REVIEWS_PUBLISHED \
  LEADS_ENABLED \
  SHOWCASE_COUNTER \
  PUBLIC_INDEX \
  SUPPORT_INTAKE
do
  grep -q "^${key}=false$" "$example"
done

for key in \
  DATA_REGION \
  PUBLIC_BASE_URL \
  APEX_HOST \
  LANDING_BASE_HOST \
  PROJECT_CONTACT_EMAIL \
  WALLET_APPLE_CERT \
  WALLET_GOOGLE_ISSUER \
  GA_MEASUREMENT_ID \
  METRIKA_COUNTER_ID \
  META_PIXEL_ID \
  GOOGLE_ADS_ID \
  S3_ENDPOINT_URL \
  PAYMENT_RECIPIENT \
  PAYMENT_INN
do
  grep -q "^${key}=$" "$example"
done

grep -q "^STORAGE_BACKEND=local$" "$example"
grep -q "^QUEUE_BACKEND=inline$" "$example"
grep -q "^MAIL_PROVIDER=console$" "$example"
grep -q "^WEBHOOK_TRANSPORT=memory$" "$example"
grep -q "^GEO_SOURCE=none$" "$example"
grep -q "OD-25" LICENSE

if grep -q "^SPDX-License-Identifier:" LICENSE; then
  echo "LICENSE must stay a placeholder while the license decision is open." >&2
  exit 1
fi

echo "on-prem package check passed"
