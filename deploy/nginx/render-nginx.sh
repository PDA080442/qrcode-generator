#!/bin/sh
# Render an nginx edge config from the environment. No product domain is built in.
set -eu

TLS_MODE="${TLS_MODE:-off}"
WWW_REDIRECT="${WWW_REDIRECT:-false}"
APEX_HOST="${APEX_HOST:-}"
CLIENT_MAX_BODY_SIZE="${CLIENT_MAX_BODY_SIZE:-2m}"
LISTEN_PORT="${LISTEN_PORT:-80}"
LISTEN_TLS_PORT="${LISTEN_TLS_PORT:-443}"
BACKEND_UPSTREAM="${BACKEND_UPSTREAM:-backend:8000}"
NGINX_CONF="${NGINX_CONF:-/etc/nginx/nginx.conf}"
NGINX_MIME="${NGINX_MIME:-/etc/nginx/mime.types}"
NGINX_ERROR_LOG="${NGINX_ERROR_LOG:-/var/log/nginx/error.log}"
NGINX_PID="${NGINX_PID:-/run/nginx.pid}"
NGINX_TEMP_ROOT="${NGINX_TEMP_ROOT:-}"

case "$TLS_MODE" in
  off|provided) ;;
  *) echo "TLS_MODE must be off or provided" >&2; exit 1 ;;
esac

case "$CLIENT_MAX_BODY_SIZE" in
  [0-9]*[kKmMgG]|[0-9]*) ;;
  *) echo "CLIENT_MAX_BODY_SIZE is invalid" >&2; exit 1 ;;
esac

case "$LISTEN_PORT" in
  ''|*[!0-9]*) echo "LISTEN_PORT must be numeric" >&2; exit 1 ;;
esac
case "$LISTEN_TLS_PORT" in
  ''|*[!0-9]*) echo "LISTEN_TLS_PORT must be numeric" >&2; exit 1 ;;
esac

case "$APEX_HOST" in
  "") ;;
  *[!A-Za-z0-9.-]*) echo "APEX_HOST contains unsupported characters" >&2; exit 1 ;;
esac

case "$BACKEND_UPSTREAM" in
  *[!A-Za-z0-9.:_-]*) echo "BACKEND_UPSTREAM contains unsupported characters" >&2; exit 1 ;;
esac

if [ "$WWW_REDIRECT" = "true" ] && [ -z "$APEX_HOST" ]; then
  echo "WWW_REDIRECT=true requires APEX_HOST" >&2
  exit 1
fi

if [ "$TLS_MODE" = "provided" ]; then
  if [ ! -f /certs/fullchain.pem ] || [ ! -f /certs/privkey.pem ]; then
    echo "TLS_MODE=provided requires /certs/fullchain.pem and /certs/privkey.pem" >&2
    exit 1
  fi
fi

WWW_SERVER=""
if [ "$WWW_REDIRECT" = "true" ]; then
  if [ "$TLS_MODE" = "provided" ]; then
    WWW_SERVER=$(cat <<EOF
server {
  listen ${LISTEN_PORT};
  listen ${LISTEN_TLS_PORT} ssl;
  server_name www.${APEX_HOST};
  ssl_certificate /certs/fullchain.pem;
  ssl_certificate_key /certs/privkey.pem;
  return 301 https://${APEX_HOST}\$request_uri;
}
EOF
)
  else
    WWW_SERVER=$(cat <<EOF
server {
  listen ${LISTEN_PORT};
  server_name www.${APEX_HOST};
  return 301 \$scheme://${APEX_HOST}\$request_uri;
}
EOF
)
  fi
fi

PROXY=$(cat <<EOF
    proxy_pass http://${BACKEND_UPSTREAM};
    proxy_set_header Host \$host;
    proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto \$scheme;
    proxy_set_header X-Request-ID \$request_id;
    proxy_redirect off;
EOF
)

if [ "$TLS_MODE" = "provided" ]; then
  EDGE=$(cat <<EOF
server {
  listen ${LISTEN_PORT};
  server_name _;
  location = /metrics { access_log off; return 404; }
  location / { return 301 https://\$host\$request_uri; }
}
server {
  listen ${LISTEN_TLS_PORT} ssl;
  server_name _;
  ssl_certificate /certs/fullchain.pem;
  ssl_certificate_key /certs/privkey.pem;
  client_max_body_size ${CLIENT_MAX_BODY_SIZE};
  server_tokens off;
  location = /metrics { access_log off; return 404; }
  location / {
${PROXY}
  }
}
EOF
)
else
  EDGE=$(cat <<EOF
server {
  listen ${LISTEN_PORT};
  server_name _;
  client_max_body_size ${CLIENT_MAX_BODY_SIZE};
  server_tokens off;
  location = /metrics { access_log off; return 404; }
  location / {
${PROXY}
  }
}
EOF
)
fi

TEMP_LINES=""
if [ -n "$NGINX_TEMP_ROOT" ]; then
  mkdir -p \
    "$NGINX_TEMP_ROOT/body" \
    "$NGINX_TEMP_ROOT/proxy" \
    "$NGINX_TEMP_ROOT/fastcgi" \
    "$NGINX_TEMP_ROOT/uwsgi" \
    "$NGINX_TEMP_ROOT/scgi"
  TEMP_LINES=$(cat <<EOF
  client_body_temp_path ${NGINX_TEMP_ROOT}/body;
  proxy_temp_path ${NGINX_TEMP_ROOT}/proxy;
  fastcgi_temp_path ${NGINX_TEMP_ROOT}/fastcgi;
  uwsgi_temp_path ${NGINX_TEMP_ROOT}/uwsgi;
  scgi_temp_path ${NGINX_TEMP_ROOT}/scgi;
EOF
)
fi

mkdir -p "$(dirname "$NGINX_CONF")"
cat > "$NGINX_CONF" <<EOF
worker_processes 1;
error_log ${NGINX_ERROR_LOG};
pid ${NGINX_PID};
events { worker_connections 1024; }
http {
  include ${NGINX_MIME};
  ${TEMP_LINES}
  log_format qr '\$time_iso8601 \$remote_addr \$request_method \$uri \$status';
  access_log /dev/stdout qr;
  ${WWW_SERVER}
  ${EDGE}
}
EOF
