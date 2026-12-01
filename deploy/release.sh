#!/usr/bin/env bash
# Build + start the stack on the server, then run the one-time schema and
# bootstrap steps. Safe to re-run: `up -d` recreates only changed services and
# alembic is a no-op at head.
#
# Usage (from the repo root on the server):
#   sudo bash deploy/release.sh            # first deploy or update
#   sudo bash deploy/release.sh --seed     # also collect real data + build today's report
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ ! -f .env ]]; then
  echo "missing .env - copy .env.example and fill it in first" >&2
  exit 1
fi

required=(SECRET_KEY POSTGRES_PASSWORD ADMIN_PASSWORD PUBLIC_BASE_URL)
for key in "${required[@]}"; do
  value="$(grep -E "^${key}=" .env | head -1 | cut -d= -f2- || true)"
  # Reject empty, the example marker, and angle-bracket placeholders.
  if [[ -z "${value}" || "${value}" == CHANGE_ME* || "${value}" == "<"* ]]; then
    echo ".env: ${key} is empty or still a placeholder" >&2
    exit 1
  fi
done

# The DSN must carry the same password as POSTGRES_PASSWORD or Postgres rejects it.
db_pw="$(grep -E '^POSTGRES_PASSWORD=' .env | cut -d= -f2-)"
if ! grep -E '^DATABASE_URL=' .env | grep -qF ":${db_pw}@"; then
  echo ".env: DATABASE_URL password does not match POSTGRES_PASSWORD" >&2
  exit 1
fi

if grep -qE '^APP_ENV=development' .env; then
  echo "warning: APP_ENV=development - secure cookies off and /api/docs public" >&2
fi
if grep -qE '^SESSION_COOKIE_SECURE=(auto|true)' .env && grep -qE '^PUBLIC_BASE_URL=http://' .env; then
  echo "warning: HTTPS is off but the session cookie is Secure; set SESSION_COOKIE_SECURE=false for plain HTTP" >&2
fi

echo "==> building images"
docker compose build

echo "==> starting postgres + redis"
docker compose up -d postgres redis
# Wait for readiness instead of sleeping a fixed time. The user name lives in
# .env, which this shell has not sourced, so ask the container itself.
for _ in $(seq 1 60); do
  if docker compose exec -T postgres sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"' >/dev/null 2>&1; then
    echo "postgres ready"
    break
  fi
  sleep 2
done

echo "==> applying migrations"
docker compose run --rm api python -m alembic upgrade head

echo "==> seeding reference data + admin"
docker compose run --rm api python -m app.cli init-db
docker compose run --rm api python -m app.cli create-admin

if [[ "${1:-}" == "--seed" ]]; then
  echo "==> collecting real data from all sources (a few minutes)"
  docker compose run --rm api python -m app.cli collect --source all
  docker compose run --rm api python -m app.cli rank
  docker compose run --rm api python -m app.cli build-report
  echo "   review the draft at /admin/reports, then publish it"
fi

echo "==> starting api / worker / beat / web"
docker compose up -d

echo "==> health"
for _ in $(seq 1 30); do
  if docker compose exec -T api python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)" >/dev/null 2>&1; then
    echo "api healthy"
    break
  fi
  sleep 2
done

docker compose ps
base="$(grep -E '^PUBLIC_BASE_URL=' .env | cut -d= -f2-)"
echo
echo "site:  ${base}"
echo "admin: ${base}/admin/login"
