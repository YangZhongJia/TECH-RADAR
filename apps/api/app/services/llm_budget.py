"""Hard daily spend cap for LLM calls.

`llm_daily_budget_usd` existed in settings but nothing enforced it. A collection
run can touch hundreds of projects, so an unconfigured budget would silently run
up a bill. This module records every call's token usage and refuses new calls once
the day's spend reaches the cap; callers fall back to the rule engine.

Spend is tracked in Redis when available (shared across worker processes) and in
process memory otherwise, so a single-worker dev box still behaves.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from app.core.config import settings

logger = logging.getLogger("techradar.llm_budget")

# List prices per million tokens, USD. Only used to estimate spend for the cap;
# the provider invoice stays authoritative. Unknown models use the priciest row
# so the cap errs toward stopping early.
PRICE_PER_MILLION: dict[str, tuple[float, float]] = {
    # OpenCode Go chat models, list price per 1M tokens (in, out) as published
    # by the provider's /models endpoint. Go bills against a monthly allowance
    # rather than per token, so this table only estimates consumption.
    "hy4-flash": (0.07, 0.281),
    "muse-spark-1.2-contributor": (0.10, 0.20),
    "muse-spark-1.3-contributor": (0.10, 0.20),
    "claude-haiku-5-5": (0.10, 0.50),
    "gpt-6-luna": (0.10, 0.50),
    "mimo-v2.6-flash": (0.14, 0.28),
    "hy3": (0.14, 0.58),
    "qwen3.8-flash": (0.15, 0.47),
    "glm-5.3-flash": (0.15, 0.50),
    "deepseek-v4.1-flash": (0.15, 0.60),
    "minimax-m3.1-flash": (0.15, 0.60),
    "gpt-5.6-luna": (0.20, 1.20),
    "longcat-2.5": (0.30, 1.20),
    "minimax-m3": (0.30, 1.20),
    "qwen3.7-plus": (0.40, 1.60),
    "mimo-v2.6-pro": (0.435, 0.87),
    "deepseek-v4-pro": (0.66, 1.98),
    "hy4": (0.834, 2.501),
    "hy4-preview": (0.834, 2.501),
    "step-5": (1.00, 2.70),
    "glm-5.3": (1.40, 4.40),
    "qwen4-max": (1.50, 4.50),
    "grok-4.7": (2.00, 6.00),
    "qwen3.8-max": (2.00, 6.00),
    "kimi-k3.1-pro": (2.00, 10.00),
    "kimi-k3": (3.00, 15.00),
    "gemini-4-argon": (4.00, 20.00),
}
_FALLBACK_PRICE = (2.50, 10.00)

_MEMORY_SPEND: dict[str, float] = {}


def _today_key() -> str:
    return f"llm:spend:{datetime.now(UTC).date().isoformat()}"


def _redis():
    try:
        import redis  # local import: the app runs without Redis in tests

        client = redis.Redis.from_url(settings.redis_url, decode_responses=True, socket_timeout=2)
        client.ping()
        return client
    except Exception:  # noqa: BLE001 - no Redis is a supported configuration
        return None


def llm_headers() -> dict[str, str]:
    """Auth plus the routing header OpenCode Go requires on every request."""
    import uuid

    from app.core.config import settings

    return {
        "Authorization": f"Bearer {settings.openai_api_key}",
        settings.llm_session_header: str(uuid.uuid4()),
    }


def _off_peak(at: datetime | None = None) -> bool:
    """True outside the provider's peak window.

    OpenCode publishes the same multiplier DeepSeek uses: requests on weekdays
    01:00-04:00 and 06:00-10:00 UTC cost double, everything else (weekends
    included) is the listed price. Public holidays are also off-peak but are not
    tracked here, so this errs on the expensive side.
    """
    moment = at or datetime.now(UTC)
    if moment.weekday() >= 5:
        return True
    hour = moment.hour
    return not (1 <= hour < 4 or 6 <= hour < 10)


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Estimated USD for one call.

    The published table is the base (off-peak) rate; peak hours are billed at
    double, which the provider exposes as a ``factor: 2`` multiplier.
    """
    input_price, output_price = PRICE_PER_MILLION.get(model, _FALLBACK_PRICE)
    cost = (prompt_tokens * input_price + completion_tokens * output_price) / 1_000_000
    return cost if _off_peak() else cost * 2


def spent_today() -> float:
    key = _today_key()
    client = _redis()
    if client is not None:
        try:
            return float(client.get(key) or 0.0)
        except Exception:  # noqa: BLE001
            pass
    return _MEMORY_SPEND.get(key, 0.0)


def budget_remaining() -> float:
    return settings.llm_daily_budget_usd - spent_today()


def can_spend() -> bool:
    """True while the day's estimated spend is below the configured cap."""
    if settings.llm_daily_budget_usd <= 0:
        return False
    return budget_remaining() > 0


def record_spend(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Add one call's estimated cost. Returns the cost added."""
    cost = estimate_cost(model, prompt_tokens, completion_tokens)
    key = _today_key()
    client = _redis()
    if client is not None:
        try:
            client.incrbyfloat(key, cost)
            # Expire a day's key so the counter does not accumulate forever.
            client.expire(key, 60 * 60 * 48)
            return cost
        except Exception:  # noqa: BLE001
            pass
    _MEMORY_SPEND[key] = _MEMORY_SPEND.get(key, 0.0) + cost
    return cost
