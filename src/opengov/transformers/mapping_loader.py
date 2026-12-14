from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from opengov.schemas.registry import DOMAIN_SCHEMAS


class SourceConfig(BaseModel):
    """Static metadata for a configured data source."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    source_id: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    organization: str = Field(min_length=1)

    original_format: Literal["csv", "xlsx", "sql", "api", "pdf"]


class MappingConfig(BaseModel):
    """Configuration for mapping source fields to a domain."""

    model_config = ConfigDict(extra="forbid")

    source: SourceConfig
    domain: str = Field(min_length=1)
    common_fields: dict[str, str]
    payload_fields: dict[str, str]


def load_mapping(file_path: str | Path) -> MappingConfig:
    """Load and validate a YAML mapping configuration."""

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"Mapping file not found: {path}")

    # Safely parse the YAML configuration.
    with path.open(encoding="utf-8") as file:
        raw_config = yaml.safe_load(file)

    # Validate the configuration structure.
    config = MappingConfig.model_validate(raw_config)

    # Ensure that the configured domain is supported.
    if config.domain not in DOMAIN_SCHEMAS:
        raise ValueError(f"Unsupported domain: {config.domain}")

    return config
