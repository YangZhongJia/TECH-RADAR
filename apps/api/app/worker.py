from __future__ import annotations

from app.core.logging import configure_logging
from app.tasks import celery_app

configure_logging()

if __name__ == "__main__":
    celery_app.start(argv=["worker", "--loglevel=INFO"])
