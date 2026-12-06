#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose -f compose.yaml -f compose.dev.yaml down
printf 'Stopped the local services. Database and media volumes were kept.\n'
