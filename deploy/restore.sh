#!/usr/bin/env bash
# Restore a custom-format dump, per TECHNICAL_DESIGN.md §15 recovery order:
# stop writers -> restore PostgreSQL -> migrate -> start API/worker -> verify.
# Usage: ./deploy/restore.sh backups/techradar-YYYYmmddTHHMMSSZ.dump
set -euo pipefail

FILE="${1:?usage: restore.sh <dump file>}"

docker compose stop api worker beat
docker compose exec -T postgres sh -c 'dropdb --if-exists -U "$POSTGRES_USER" "$POSTGRES_DB"'
docker compose exec -T postgres sh -c 'createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
docker compose exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner' < "$FILE"
docker compose run --rm api python -m alembic upgrade head
docker compose up -d api worker beat
# API is not published on the host; check it through the compose network.
docker compose exec -T api python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"
echo "restore complete"
