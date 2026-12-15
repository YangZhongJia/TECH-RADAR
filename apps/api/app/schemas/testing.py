"""Pydantic models for the /testing channel.

Public cards are flat shapes the hub and listing pages render directly; the
detail models extend them with body copy so a single fetch is enough. Admin
models carry every editable field plus the lifecycle columns, because the
editor form posts whatever the operator touched.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.base import InputModel
from app.schemas.public import ProjectCard


class CategoryCard(BaseModel):
    key: str
    name: str
    description: str
    count: int


class FeatureOut(BaseModel):
    title: str
    body: str = ""


class SeoOut(BaseModel):
    title: str | None = None
    description: str | None = None


class ToolCard(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str
    vendor: str | None = None
    category_key: str
    category_name: str
    summary_zh: str
    pricing_model: str
    price_note: str | None = None
    deployment: str
    verdict: str
    editor_score: float | None = None
    logo_url: str | None = None
    featured_rank: int | None = None
    last_verified_at: date | None = None


class ReviewCard(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    title: str
    dek: str | None = None
    verdict: str
    tested_at: date | None = None
    author: str
    tool_name: str | None = None
    cover_image_url: str | None = None
    published_at: datetime | None = None


class ToolDetail(ToolCard):
    description_md_zh: str = ""
    description_md_en: str | None = None
    features: list[FeatureOut] = []
    pros: list[str] = []
    cons: list[str] = []
    best_for: list[str] = []
    not_for: list[str] = []
    tested_at: date | None = None
    website_url: str
    repo_url: str | None = None
    sponsor_label: str | None = None
    project: ProjectCard | None = None
    reviews: list[ReviewCard] = []
    seo: SeoOut


class ReviewDetail(ReviewCard):
    body_md: str = ""
    body_md_en: str | None = None
    test_env: dict[str, Any] = {}
    seo: SeoOut
    tool: ToolCard | None = None


class SubscribeInfo(BaseModel):
    weekly_issue: str
    subscriber_count: int = 0


class TestingOverview(BaseModel):
    total_tools: int
    total_reviews: int
    last_verified_at: date | None = None
    featured: list[ToolCard] = []
    categories: list[CategoryCard] = []
    latest_reviews: list[ReviewCard] = []
    daily_items: list[Any] = []
    subscribe: SubscribeInfo


class FeatureIn(InputModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    body: str = ""


class ToolIn(InputModel):
    model_config = ConfigDict(extra="forbid")

    slug: str = Field(min_length=1, max_length=180)
    name: str = Field(min_length=1, max_length=160)
    vendor: str | None = Field(default=None, max_length=160)
    website_url: str = Field(min_length=1)
    repo_url: str | None = None
    project_id: UUID | None = None
    logo_url: str | None = None
    category_key: str = Field(min_length=1, max_length=60)
    summary_zh: str = Field(default="", max_length=300)
    summary_en: str | None = Field(default=None, max_length=300)
    description_md_zh: str = ""
    description_md_en: str | None = None
    pricing_model: str = "unknown"
    price_note: str | None = Field(default=None, max_length=200)
    deployment: str = "unknown"
    features: list[FeatureIn] = []
    pros: list[str] = []
    cons: list[str] = []
    best_for: list[str] = []
    not_for: list[str] = []
    editor_score: float | None = None
    verdict: str = "watch"
    tested_at: date | None = None
    last_verified_at: date | None = None
    featured_rank: int | None = None
    sponsor_label: str | None = Field(default=None, max_length=60)
    seo_title: str | None = Field(default=None, max_length=200)
    seo_description: str | None = Field(default=None, max_length=300)


class ToolPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: str | None = Field(default=None, min_length=1, max_length=180)
    name: str | None = Field(default=None, min_length=1, max_length=160)
    vendor: str | None = Field(default=None, max_length=160)
    website_url: str | None = Field(default=None, min_length=1)
    repo_url: str | None = None
    project_id: UUID | None = None
    logo_url: str | None = None
    category_key: str | None = Field(default=None, min_length=1, max_length=60)
    summary_zh: str | None = Field(default=None, max_length=300)
    summary_en: str | None = Field(default=None, max_length=300)
    description_md_zh: str | None = None
    description_md_en: str | None = None
    pricing_model: str | None = None
    price_note: str | None = Field(default=None, max_length=200)
    deployment: str | None = None
    features: list[FeatureIn] | None = None
    pros: list[str] | None = None
    cons: list[str] | None = None
    best_for: list[str] | None = None
    not_for: list[str] | None = None
    editor_score: float | None = None
    verdict: str | None = None
    tested_at: date | None = None
    last_verified_at: date | None = None
    status: str | None = None
    featured_rank: int | None = None
    sponsor_label: str | None = Field(default=None, max_length=60)
    seo_title: str | None = Field(default=None, max_length=200)
    seo_description: str | None = Field(default=None, max_length=300)


class ToolAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    name: str
    vendor: str | None = None
    website_url: str
    repo_url: str | None = None
    project_id: UUID | None = None
    logo_url: str | None = None
    category_key: str
    category_name: str
    summary_zh: str
    summary_en: str | None = None
    description_md_zh: str
    description_md_en: str | None = None
    pricing_model: str
    price_note: str | None = None
    deployment: str
    features: list[FeatureOut] = []
    pros: list[str] = []
    cons: list[str] = []
    best_for: list[str] = []
    not_for: list[str] = []
    editor_score: float | None = None
    verdict: str
    tested_at: date | None = None
    last_verified_at: date | None = None
    status: str
    featured_rank: int | None = None
    sponsor_label: str | None = None
    seo_title: str | None = None
    seo_description: str | None = None
    created_at: datetime
    updated_at: datetime


class ReviewIn(InputModel):
    model_config = ConfigDict(extra="forbid")

    slug: str = Field(min_length=1, max_length=180)
    title: str = Field(min_length=1, max_length=300)
    tool_id: UUID | None = None
    dek: str | None = Field(default=None, max_length=500)
    body_md: str = ""
    body_md_en: str | None = None
    verdict: str = "reference"
    tested_at: date | None = None
    test_env: dict[str, Any] = {}
    author: str = Field(default="TECH RADAR", max_length=120)
    cover_image_url: str | None = None
    seo_title: str | None = Field(default=None, max_length=200)
    seo_description: str | None = Field(default=None, max_length=300)


class ReviewPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: str | None = Field(default=None, min_length=1, max_length=180)
    title: str | None = Field(default=None, min_length=1, max_length=300)
    tool_id: UUID | None = None
    dek: str | None = Field(default=None, max_length=500)
    body_md: str | None = None
    body_md_en: str | None = None
    verdict: str | None = None
    tested_at: date | None = None
    test_env: dict[str, Any] | None = None
    author: str | None = Field(default=None, max_length=120)
    cover_image_url: str | None = None
    status: str | None = None
    seo_title: str | None = Field(default=None, max_length=200)
    seo_description: str | None = Field(default=None, max_length=300)


class ReviewAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    tool_id: UUID | None = None
    tool_name: str | None = None
    title: str
    dek: str | None = None
    body_md: str
    body_md_en: str | None = None
    verdict: str
    tested_at: date | None = None
    test_env: dict[str, Any] = {}
    author: str
    cover_image_url: str | None = None
    status: str
    published_at: datetime | None = None
    seo_title: str | None = None
    seo_description: str | None = None
    created_at: datetime
    updated_at: datetime


class VerifyIn(InputModel):
    model_config = ConfigDict(extra="forbid")

    verified_at: date | None = None
