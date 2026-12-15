"""Shared base for request payloads.

PostgreSQL text columns reject 0x00 outright (`psycopg.errors.DataError`), so a
visitor who pastes a NUL byte into a feedback box or a search term used to get a
500 instead of an answer. Stripping the byte on the way in is the fix; it has no
legitimate use in any field these schemas accept.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, model_validator


def strip_nul(value: Any) -> Any:
    """Remove NUL bytes from every string in a JSON-like structure."""
    if isinstance(value, str):
        return value.replace("\x00", "")
    if isinstance(value, dict):
        return {key: strip_nul(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [strip_nul(item) for item in value]
    return value


class InputModel(BaseModel):
    """Request body model: sanitised before validation runs."""

    @model_validator(mode="before")
    @classmethod
    def _strip_nul(cls, data: Any) -> Any:
        return strip_nul(data)
