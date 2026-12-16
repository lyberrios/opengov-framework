from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from opengov.quality.identifiers import generate_record_id
from opengov.schemas.base import PublicRecord, SourceInfo
from opengov.schemas.registry import validate_record
from opengov.transformers.mapping_loader import MappingConfig


class RecordTransformer:
    """Transform raw records into a unified public data schema."""

    def __init__(self, mapping: MappingConfig) -> None:
        self.mapping = mapping

    @staticmethod
    def _normalize_value(value: Any) -> Any:
        """Normalize empty values and surrounding whitespace."""

        if isinstance(value, str):
            value = value.strip()

            if not value:
                return None

        return value

    def _map_fields(
        self,
        raw_record: dict[str, Any],
        field_mapping: dict[str, str],
    ) -> dict[str, Any]:
        """Map source columns to their corresponding target fields."""

        mapped_fields = {}

        for target_field, source_field in field_mapping.items():
            if source_field not in raw_record:
                raise ValueError(f"Missing source field: {source_field}")

            mapped_fields[target_field] = self._normalize_value(
                raw_record[source_field]
            )

        return mapped_fields

    def transform(
        self,
        raw_record: dict[str, Any],
        fetched_at: datetime | None = None,
    ) -> PublicRecord:
        """Transform and validate a single public data record."""

        # Map common fields and domain-specific fields separately.
        common_fields = self._map_fields(
            raw_record,
            self.mapping.common_fields,
        )

        payload = self._map_fields(
            raw_record,
            self.mapping.payload_fields,
        )

        # Attach source metadata and extraction timestamp.
        source = SourceInfo(
            **self.mapping.source.model_dump(),
            fetched_at=fetched_at or datetime.now(UTC),
        )

        # Assemble the unified public record.
        record_data = {
            **common_fields,
            "id": uuid4(),
            "domain": self.mapping.domain,
            "organization": self.mapping.source.organization,
            "source": source.model_dump(),
            "payload": payload,
        }
        # Validate and normalize the complete record first.
        record = validate_record(record_data)

        # Build a fallback identity from normalized record content.
        fallback_data = record.model_dump(
            mode="json",
            exclude={
                "id",
                "source",
                "quality_score",
            },
        )

        # Generate a stable identifier for the validated record.
        record_id = generate_record_id(
            domain=record.domain,
            source_id=record.source.source_id,
            external_id=record.external_id,
            fallback_data=fallback_data,
        )

        return record.model_copy(update={"id": record_id})
