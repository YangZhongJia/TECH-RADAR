#!/usr/bin/env bash
# Nightly PostgreSQL backup + retention, per TECHNICAL_DESIGN.md §15.
# Usage: ./deploy/backup.sh [backup_dir]   (default: ./backups, keep 14 days)
set -euo pipefail

DIR="${1:-./backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

mkdir -p "$DIR"
# Read the credentials from inside the container: .env is not sourced here.
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --compress=6' \
  > "$DIR/techradar-$STAMP.dump"

find "$DIR" -name 'techradar-*.dump' -mtime +"$KEEP_DAYS" -print -delete
echo "backup written: $DIR/techradar-$STAMP.dump"
