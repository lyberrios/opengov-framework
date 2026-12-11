from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SourceInfo(BaseModel):
    """Metadata describing the origin of a public record."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )
    source_id: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    organization: str = Field(min_length=1)
    fetched_at: datetime

    original_format: Literal["csv", "xlsx", "sql", "api", "pdf"]


class PublicRecord(BaseModel):
    """Common structure shared by all public data domains."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )
    id: UUID
    domain: str = Field(min_length=1)
    external_id: str | None = None

    title: str = Field(min_length=1)
    description: str | None = None
    organization: str = Field(min_length=1)
    location: str | None = None
    record_date: date | None = None

    # Preserve the origin and extraction metadata.
    source: SourceInfo

    # None indicates that quality has not been evaluated yet.
    quality_score: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    # Domain-specific data validated through the registry.
    payload: dict[str, Any]
