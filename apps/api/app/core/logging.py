from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime

from app.core.config import settings

SENSITIVE_KEYS = {"authorization", "cookie", "set-cookie", "password", "token", "api_key", "secret"}


def _redact(value):
    if isinstance(value, dict):
        return {
            key: ("***" if any(s in str(key).lower() for s in SENSITIVE_KEYS) else _redact(val))
            for key, val in value.items()
        }
    if isinstance(value, list | tuple):
        return [_redact(item) for item in value]
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "service": settings.app_name,
            "logger": record.name,
            "event": record.getMessage(),
        }
        for key in ("request_id", "task_id", "source_code", "duration_ms", "error_code"):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(_redact(payload), ensure_ascii=False)


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(settings.log_level.upper())
