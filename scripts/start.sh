#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/create_local_env.py
docker info >/dev/null
docker compose version
compose=(docker compose -f compose.yaml -f compose.dev.yaml)
"${compose[@]}" build app
"${compose[@]}" up -d --wait db
"${compose[@]}" run --rm app python manage.py migrate --noinput
"${compose[@]}" run --rm app python manage.py seed_roles
"${compose[@]}" run --rm app python manage.py collectstatic --clear --noinput
"${compose[@]}" up -d --wait app nginx
printf '\nPortal is running. Default URL: http://localhost:8080 (see PORTAL_PORT in .env).\n'
printf 'Create the first local account with: bash scripts/manage.sh createsuperuser\n'
