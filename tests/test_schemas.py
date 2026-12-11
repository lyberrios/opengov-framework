from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from opengov.schemas.budget import BudgetPayload
from opengov.schemas.registry import validate_record


@pytest.fixture
def sample_record():
    """Create a reusable sample public budget record."""

    return {
        "id": uuid4(),
        "domain": "budget",
        "external_id": "BUD-001",
        "title": "Education Budget 2025",
        "organization": "Municipality A",
        "location": "District A",
        "source": {
            "source_id": "budget-2025",
            "source_name": "Municipal Budget 2025",
            "organization": "Municipality A",
            "fetched_at": datetime.now(UTC),
            "original_format": "csv",
        },
        "payload": {
            "fiscal_year": 2025,
            "category": "Education",
            "amount_allocated": "500000.00",
            "amount_executed": "320000.00",
            "currency": "USD",
        },
    }


def test_valid_budget_record(sample_record):
    """A valid record should pass both validation layers."""

    record = validate_record(sample_record)

    assert record.domain == "budget"
    assert record.payload["fiscal_year"] == 2025
    assert record.payload["amount_allocated"] == Decimal("500000.00")
    assert record.quality_score is None


def test_negative_budget_amount():
    """Negative budget allocations must be rejected."""

    with pytest.raises(ValidationError):
        BudgetPayload(
            fiscal_year=2025,
            category="Education",
            amount_allocated="-1000",
            currency="USD",
        )


def test_invalid_fiscal_year(sample_record):
    """Invalid fiscal years must be rejected."""

    sample_record["payload"]["fiscal_year"] = "invalid"

    with pytest.raises(ValidationError):
        validate_record(sample_record)


def test_unsupported_domain(sample_record):
    """Unregistered domains must be rejected."""

    sample_record["domain"] = "unknown_domain"

    with pytest.raises(ValueError, match="Unsupported domain"):
        validate_record(sample_record)


def test_invalid_source_format(sample_record):
    """Unsupported source formats must be rejected."""

    sample_record["source"]["original_format"] = "unknown"

    with pytest.raises(ValidationError):
        validate_record(sample_record)


def test_missing_required_field(sample_record):
    """Records without required fields must be rejected."""

    del sample_record["title"]

    with pytest.raises(ValidationError):
        validate_record(sample_record)


def test_invalid_quality_score(sample_record):
    """Quality scores must remain between zero and one."""

    sample_record["quality_score"] = 1.5

    with pytest.raises(ValidationError):
        validate_record(sample_record)


def test_invalid_currency(sample_record):
    """Currency must follow the three-letter format."""

    sample_record["payload"]["currency"] = "dollars"

    with pytest.raises(ValidationError):
        validate_record(sample_record)


def test_unexpected_payload_field(sample_record):
    """Undefined domain fields must be rejected."""

    sample_record["payload"]["unexpected_field"] = "value"

    with pytest.raises(ValidationError):
        validate_record(sample_record)
