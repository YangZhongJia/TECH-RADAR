# TECH RADAR API image
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    # pip's rich progress bar spawns threads; on small builders that aborts the
    # install, and plain log lines are easier to read in CI anyway.
    PIP_PROGRESS_BAR=off

WORKDIR /srv

# Mirrors make builds fast (or possible) in mainland China. Empty = official PyPI.
ARG PIP_INDEX_URL=

# No apt packages: the healthcheck uses python's own urllib, so the image
# builds without a network-dependent OS layer.

COPY pyproject.toml ./
COPY app ./app
# Empty arg = official PyPI; a mirror URL is written into pip config once.
RUN if [ -n "$PIP_INDEX_URL" ]; then pip config set global.index-url "$PIP_INDEX_URL"; fi \
    && pip install --upgrade pip && pip install .

# Alembic config and migrations ship with the image: `docker compose run --rm api
# python -m alembic upgrade head` is the documented schema step, and it fails
# without these files.
COPY alembic.ini ./
COPY alembic ./alembic

# The avatar cache lives on a named volume. Docker seeds a new volume from the
# image, ownership included, so the directory has to exist and belong to the
# runtime user here — otherwise the process runs as uid 10001 against a
# root-owned mount, every write fails, and the cache silently stays empty.
RUN useradd --create-home --uid 10001 techradar \
    && mkdir -p /var/cache/techradar-avatars \
    && chown -R techradar /srv /var/cache/techradar-avatars
USER techradar

EXPOSE 8000
# Behind nginx every request arrives from the proxy; without these flags the
# rate limiter and audit logs would see one client (the proxy) for everyone.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
