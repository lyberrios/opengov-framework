from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

import pytest
from pydantic import ValidationError

from opengov.transformers.mapping_loader import MappingConfig
from opengov.transformers.record_transformer import RecordTransformer


@pytest.fixture
def mapping():
    """Create a reusable budget mapping configuration."""

    return MappingConfig.model_validate(
        {
            "source": {
                "source_id": "test-budget",
                "source_name": "Test Budget Dataset",
                "organization": "Test Ministry",
                "original_format": "csv",
            },
            "domain": "budget",
            "common_fields": {
                "external_id": "RecordID",
                "title": "ProjectName",
                "location": "Region",
            },
            "payload_fields": {
                "fiscal_year": "Year",
                "category": "Department",
                "subcategory": "Subcategory",
                "amount_allocated": "Allocated",
                "amount_executed": "Executed",
                "currency": "Currency",
            },
        }
    )


@pytest.fixture
def raw_record():
    """Create a representative raw budget record."""

    return {
        "RecordID": "B001",
        "ProjectName": "School renovation",
        "Region": "District A",
        "Year": "2025",
        "Department": "Education",
        "Subcategory": "Infrastructure",
        "Allocated": "500000.00",
        "Executed": "320000.00",
        "Currency": "USD",
    }


def test_transform_valid_record(mapping, raw_record):
    """Transform and validate a complete budget record."""

    transformer = RecordTransformer(mapping)
    record = transformer.transform(raw_record)

    assert record.domain == "budget"
    assert record.external_id == "B001"
    assert record.title == "School renovation"
    assert record.organization == "Test Ministry"
    assert record.location == "District A"
    assert record.payload["fiscal_year"] == 2025
    assert record.payload["amount_allocated"] == Decimal("500000.00")


def test_transform_generates_uuid(mapping, raw_record):
    """Generate a valid internal record identifier."""

    record = RecordTransformer(mapping).transform(raw_record)

    assert isinstance(record.id, UUID)


def test_transform_preserves_source(mapping, raw_record):
    """Preserve source metadata and extraction time."""

    fetched_at = datetime(2025, 1, 1, tzinfo=UTC)

    record = RecordTransformer(mapping).transform(
        raw_record,
        fetched_at=fetched_at,
    )

    assert record.source.source_id == "test-budget"
    assert record.source.original_format == "csv"
    assert record.source.fetched_at == fetched_at


def test_transform_missing_source_field(mapping, raw_record):
    """Reject records with missing mapped columns."""

    del raw_record["Allocated"]

    with pytest.raises(
        ValueError,
        match="Missing source field: Allocated",
    ):
        RecordTransformer(mapping).transform(raw_record)


def test_transform_strips_whitespace(mapping, raw_record):
    """Remove unnecessary surrounding whitespace."""

    raw_record["Department"] = "  Education  "

    record = RecordTransformer(mapping).transform(raw_record)

    assert record.payload["category"] == "Education"


def test_transform_empty_optional_fields(mapping, raw_record):
    """Normalize empty optional fields to None."""

    raw_record["Region"] = ""
    raw_record["Executed"] = "   "

    record = RecordTransformer(mapping).transform(raw_record)

    assert record.location is None
    assert record.payload["amount_executed"] is None


def test_transform_invalid_amount(mapping, raw_record):
    """Reject negative allocated amounts."""

    raw_record["Allocated"] = "-500"

    with pytest.raises(ValidationError):
        RecordTransformer(mapping).transform(raw_record)


def test_transform_invalid_year(mapping, raw_record):
    """Reject invalid fiscal years."""

    raw_record["Year"] = "1800"

    with pytest.raises(ValidationError):
        RecordTransformer(mapping).transform(raw_record)


def test_transform_preserves_raw_record(mapping, raw_record):
    """Ensure transformation does not modify source data."""

    original = raw_record.copy()

    RecordTransformer(mapping).transform(raw_record)

    assert raw_record == original


def test_transform_deterministic_id(mapping, raw_record):
    """Preserve record identity across transformations."""

    transformer = RecordTransformer(mapping)

    first = transformer.transform(raw_record)
    second = transformer.transform(raw_record)

    assert first.id == second.id
    assert first.id.version == 5


def test_transform_updated_record_identity(mapping, raw_record):
    """Preserve identity when a budget amount changes."""

    transformer = RecordTransformer(mapping)

    first = transformer.transform(raw_record)

    raw_record["Allocated"] = "600000.00"

    second = transformer.transform(raw_record)

    assert first.id == second.id
    assert first.payload["amount_allocated"] != second.payload["amount_allocated"]


def test_transform_fallback_identity(mapping, raw_record):
    """Generate stable IDs without external identifiers."""

    raw_record["RecordID"] = ""

    transformer = RecordTransformer(mapping)

    first = transformer.transform(raw_record)
    second = transformer.transform(raw_record)

    assert first.external_id is None
    assert first.id == second.id
