from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.base import InputModel
from app.schemas.subscriptions import UtmIn


class SegmentIn(InputModel):
    """The audience filter an operator edits. Status is always confirmed."""

    status: list[str] = Field(default_factory=lambda: ["confirmed"])
    interests: list[str] = Field(default_factory=list)
    source: str | None = None


class CampaignIn(InputModel):
    subject: str = Field(min_length=1, max_length=300)
    preheader: str | None = Field(default=None, max_length=300)
    body_md: str = Field(min_length=1)
    segment: SegmentIn = Field(default_factory=SegmentIn)


class CampaignPatch(BaseModel):
    subject: str | None = Field(default=None, min_length=1, max_length=300)
    preheader: str | None = Field(default=None, max_length=300)
    body_md: str | None = None
    segment: SegmentIn | None = None


class TestCampaignIn(InputModel):
    email: str = Field(min_length=5, max_length=320)


class CampaignOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    subject: str
    preheader: str | None = None
    body_md: str
    segment: dict[str, Any]
    status: str
    scheduled_at: datetime | None = None
    sent_at: datetime | None = None
    created_by: UUID | None = None
    total_recipients: int
    sent_count: int
    failed_count: int
    created_at: datetime
    updated_at: datetime


class DeliveryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subscriber_id: UUID
    status: str
    error: str | None = None
    sent_at: datetime | None = None


class CampaignDetail(CampaignOut):
    recent_failures: list[DeliveryOut] = Field(default_factory=list)


class CampaignSendOut(BaseModel):
    status: str
    total_recipients: int


class SubscriberStatsOut(BaseModel):
    total: int
    confirmed: int
    pending: int
    unsubscribed: int
    bounced: int
    deleted: int
    new_7d: int
    confirm_rate: float


class FunnelRates(BaseModel):
    visit_to_submit: float
    submit_to_confirm: float
    confirm_to_unsub: float


class SourceStatOut(BaseModel):
    source: str
    visits: int
    submits: int
    confirms: int
    confirm_rate: float


class FunnelOut(BaseModel):
    range_days: int
    visits: int
    subscribe_views: int
    submits: int
    confirms: int
    unsubscribes: int
    rates: FunnelRates
    sources: list[SourceStatOut] = []


class SeoHealthOut(BaseModel):
    tools_published: int
    reviews_published: int
    tools_missing_seo_title: int
    tools_missing_seo_description: int
    tools_missing_description: int
    tools_never_verified: int
    reviews_missing_seo_title: int
    reviews_missing_seo_description: int
    reviews_missing_body: int
    sitemap_urls: dict[str, int]


class EventIn(InputModel):
    """`metadata` stays `metadata` over the wire; the column is `payload`."""

    name: str = Field(min_length=1, max_length=40)
    path: str = Field(min_length=1, max_length=300)
    referrer: str | None = Field(default=None, max_length=2000)
    utm: UtmIn | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    session_id: str | None = Field(default=None, max_length=64)
