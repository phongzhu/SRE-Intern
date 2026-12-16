#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/create_local_env.py
docker info >/dev/null
docker compose version
compose=(docker compose -f compose.yaml -f compose.dev.yaml)
"${compose[@]}" config --quiet
"${compose[@]}" build app
"${compose[@]}" up -d --wait db
"${compose[@]}" run --rm app python manage.py migrate --noinput
"${compose[@]}" run --rm app python manage.py seed_roles
"${compose[@]}" run --rm app python manage.py collectstatic --clear --noinput
"${compose[@]}" up -d --wait app nginx
portal_address=$("${compose[@]}" port nginx 80)
printf '\nPortal is running at http://%s\n' "$portal_address"
printf 'Create the first local account with: bash scripts/manage.sh createsuperuser\n'
