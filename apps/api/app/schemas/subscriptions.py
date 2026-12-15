from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.base import InputModel


class UtmIn(InputModel):
    """Attribution as the frontend reads it from the landing URL."""

    source: str | None = Field(default=None, max_length=120)
    medium: str | None = Field(default=None, max_length=120)
    campaign: str | None = Field(default=None, max_length=160)
    content: str | None = Field(default=None, max_length=160)
    term: str | None = Field(default=None, max_length=160)


class SubscribeIn(InputModel):
    # Length only here; the format check lives in the service so a bad address
    # returns INVALID_EMAIL rather than a generic VALIDATION_ERROR.
    email: str = Field(min_length=3, max_length=320)
    frequency: str = Field(default="weekly", max_length=20)
    interests: list[str] = Field(default_factory=list, max_length=8)
    # The checkbox is not decoration: without a server-side check any script
    # could enrol an address it does not own, and `consent_at` would be a lie.
    consent: bool = False
    source: str | None = Field(default=None, max_length=80)
    utm: UtmIn | None = None
    referrer: str | None = Field(default=None, max_length=2000)


class SubscribeOut(BaseModel):
    status: Literal["accepted"] = "accepted"


class TokenIn(InputModel):
    # No minimum length: a short token must reach the service and answer
    # TOKEN_INVALID, not fail validation with a different code.
    token: str = Field(default="", max_length=400)


class ConfirmOut(BaseModel):
    status: str
    frequency: str


class StatusOut(BaseModel):
    email_masked: str
    status: str
    frequency: str
    interests: list[str]
    confirmed_at: datetime | None = None


class PreferencesPatchIn(InputModel):
    token: str | None = Field(default=None, max_length=400)
    frequency: str | None = Field(default=None, max_length=20)
    interests: list[str] | None = Field(default=None, max_length=8)


class PreferencesOut(BaseModel):
    status: str = "ok"
    frequency: str
    interests: list[str]


class UnsubscribeOut(BaseModel):
    status: Literal["unsubscribed"] = "unsubscribed"


class OkOut(BaseModel):
    status: str = "ok"


class SubscriberRowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email_masked: str
    status: str
    frequency: str
    interests: list[str]
    source: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    created_at: datetime
    confirmed_at: datetime | None = None
    last_sent_at: datetime | None = None
