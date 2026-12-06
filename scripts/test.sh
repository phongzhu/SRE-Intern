#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose -f compose.yaml -f compose.dev.yaml exec app python manage.py check
docker compose -f compose.yaml -f compose.dev.yaml exec app python manage.py makemigrations --check --dry-run
docker compose -f compose.yaml -f compose.dev.yaml exec app python manage.py test --noinput
docker compose -f compose.yaml -f compose.dev.yaml exec app python manage.py check_pdf
