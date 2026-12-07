#!/bin/sh
set -eu
DIR=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
"$DIR/render-nginx.sh"
exec nginx -g "daemon off;"
