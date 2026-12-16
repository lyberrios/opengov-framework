from uuid import UUID

import pytest

from opengov.quality.identifiers import generate_record_id


def test_generate_valid_uuid():
    """Generate a valid version 5 UUID."""

    record_id = generate_record_id("budget", "source-001", "B001")

    assert isinstance(record_id, UUID)
    assert record_id.version == 5


def test_same_identity_same_uuid():
    """Generate the same UUID for the same identity."""

    first = generate_record_id("budget", "source-001", "B001")

    second = generate_record_id("budget", "source-001", "B001")

    assert first == second


def test_different_external_ids():
    """Distinguish records from the same source."""

    first = generate_record_id("budget", "source-001", "B001")

    second = generate_record_id("budget", "source-001", "B002")

    assert first != second


def test_different_sources():
    """Distinguish identical external IDs across sources."""

    first = generate_record_id("budget", "source-001", "B001")

    second = generate_record_id("budget", "source-002", "B001")

    assert first != second


def test_different_domains():
    """Distinguish records belonging to different domains."""

    first = generate_record_id("budget", "source-001", "B001")

    second = generate_record_id("public_works", "source-001", "B001")

    assert first != second


def test_fallback_is_deterministic():
    """Generate stable IDs when no external ID exists."""

    first = generate_record_id(
        "budget",
        "source-001",
        fallback_data={
            "year": 2025,
            "category": "Education",
        },
    )

    second = generate_record_id(
        "budget",
        "source-001",
        fallback_data={
            "category": "Education",
            "year": 2025,
        },
    )

    assert first == second


def test_different_fallback_content():
    """Distinguish different records without external IDs."""

    first = generate_record_id(
        "budget",
        "source-001",
        fallback_data={"amount": 500000},
    )

    second = generate_record_id(
        "budget",
        "source-001",
        fallback_data={"amount": 300000},
    )

    assert first != second


def test_external_id_has_priority():
    """Preserve identity when record content changes."""

    first = generate_record_id(
        "budget",
        "source-001",
        "B001",
        fallback_data={"amount": 500000},
    )

    second = generate_record_id(
        "budget",
        "source-001",
        "B001",
        fallback_data={"amount": 600000},
    )

    assert first == second


def test_missing_identity():
    """Reject records without identification data."""

    with pytest.raises(ValueError):
        generate_record_id(
            "budget",
            "source-001",
        )


def test_empty_source_id():
    """Reject an empty source identifier."""

    with pytest.raises(ValueError):
        generate_record_id(
            "budget",
            "",
            "B001",
        )
