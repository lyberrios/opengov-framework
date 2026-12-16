from datetime import UTC, datetime
from uuid import uuid4

import pytest

from opengov.quality.quality_engine import DataQualityEngine
from opengov.schemas.registry import validate_record


@pytest.fixture
def budget_data():
    """Create a complete budget record for quality testing."""

    return {
        "id": uuid4(),
        "domain": "budget",
        "external_id": "B001",
        "title": "School renovation",
        "organization": "Test Ministry",
        "location": "District A",
        "source": {
            "source_id": "test-quality",
            "source_name": "Test Budget",
            "organization": "Test Ministry",
            "fetched_at": datetime.now(UTC),
            "original_format": "csv",
        },
        "payload": {
            "fiscal_year": 2025,
            "category": "Education",
            "subcategory": "Infrastructure",
            "amount_allocated": "500000.00",
            "amount_executed": "320000.00",
            "currency": "USD",
        },
    }


def test_complete_record(budget_data):
    """Assign a perfect score to a complete consistent record."""

    record = validate_record(budget_data)
    report = DataQualityEngine().evaluate(record)

    assert report.completeness == 1.0
    assert report.consistency == 1.0
    assert report.overall_score == 1.0
    assert report.missing_fields == []
    assert report.warnings == []


def test_missing_location(budget_data):
    """Detect missing location information."""

    budget_data["location"] = None

    record = validate_record(budget_data)
    report = DataQualityEngine().evaluate(record)

    assert "location" in report.missing_fields
    assert report.completeness == pytest.approx(8 / 9, abs=0.0001)


def test_multiple_missing_fields(budget_data):
    """Calculate completeness with several missing fields."""

    budget_data["location"] = None
    budget_data["payload"]["subcategory"] = None
    budget_data["payload"]["amount_executed"] = None

    record = validate_record(budget_data)
    report = DataQualityEngine().evaluate(record)

    assert len(report.missing_fields) == 3
    assert report.completeness == pytest.approx(6 / 9, abs=0.0001)


def test_budget_consistency_warning(budget_data):
    """Flag executed amounts exceeding allocated amounts."""

    budget_data["payload"]["amount_executed"] = "600000.00"

    record = validate_record(budget_data)
    report = DataQualityEngine().evaluate(record)

    assert report.consistency == 0.0
    assert report.overall_score == 0.7
    assert len(report.warnings) == 1


def test_consistency_not_evaluable(budget_data):
    """Use completeness when execution data is unavailable."""

    budget_data["payload"]["amount_executed"] = None

    record = validate_record(budget_data)
    report = DataQualityEngine().evaluate(record)

    assert report.consistency is None
    assert report.overall_score == report.completeness


def test_zero_amount_is_present(budget_data):
    """Treat zero as a valid financial value."""

    budget_data["payload"]["amount_executed"] = "0"

    record = validate_record(budget_data)
    report = DataQualityEngine().evaluate(record)

    assert "amount_executed" not in report.missing_fields
    assert report.completeness == 1.0
    assert report.consistency == 1.0


def test_weighted_quality_score(budget_data):
    """Calculate the weighted overall quality score."""

    budget_data["location"] = None

    record = validate_record(budget_data)
    report = DataQualityEngine().evaluate(record)

    expected = 0.7 * (8 / 9) + 0.3

    assert report.overall_score == pytest.approx(expected, abs=0.0001)


def test_quality_does_not_modify_record(budget_data):
    """Ensure quality evaluation preserves the original record."""

    record = validate_record(budget_data)
    original = record.model_dump()

    DataQualityEngine().evaluate(record)

    assert record.model_dump() == original
