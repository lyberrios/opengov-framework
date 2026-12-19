import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime

import pytest

from opengov.pipeline.models import RejectedRecord
from opengov.quality.identifiers import generate_record_id
from opengov.schemas.registry import validate_record
from opengov.storage.sqlite_storage import SQLiteStorage


def test_storage_creates_database(tmp_path):
    """Create a database file automatically."""

    db_path = tmp_path / "opengov.db"

    SQLiteStorage(db_path)

    assert db_path.exists()
    assert db_path.is_file()


def test_storage_creates_parent_directory(tmp_path):
    """Create missing database directories."""

    db_path = tmp_path / "storage" / "opengov.db"

    SQLiteStorage(db_path)

    assert db_path.exists()


def test_storage_creates_required_tables(tmp_path):
    """Create all required storage tables."""

    db_path = tmp_path / "opengov.db"

    SQLiteStorage(db_path)

    with closing(sqlite3.connect(db_path)) as connection:
        rows = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            """
        ).fetchall()

    tables = {row[0] for row in rows}

    assert "public_records" in tables
    assert "rejected_records" in tables


def test_storage_creates_indexes(tmp_path):
    """Create indexes for common database queries."""

    db_path = tmp_path / "opengov.db"

    SQLiteStorage(db_path)

    with closing(sqlite3.connect(db_path)) as connection:
        rows = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'index'
            """
        ).fetchall()

    indexes = {row[0] for row in rows}

    assert "idx_public_records_domain" in indexes
    assert "idx_public_records_source" in indexes
    assert "idx_rejected_records_source" in indexes


def test_storage_repeated_initialization(tmp_path):
    """Allow repeated initialization without schema errors."""

    db_path = tmp_path / "opengov.db"

    storage = SQLiteStorage(db_path)

    storage.initialize()
    storage.initialize()

    assert db_path.exists()


@pytest.fixture
def public_record():
    """Create a validated public budget record."""

    return validate_record(
        {
            "id": generate_record_id(
                "budget",
                "test-storage",
                "B001",
            ),
            "domain": "budget",
            "external_id": "B001",
            "title": "School renovation",
            "organization": "Test Ministry",
            "location": "District A",
            "quality_score": 1.0,
            "source": {
                "source_id": "test-storage",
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
    )


def test_storage_saves_public_record(tmp_path, public_record):
    """Persist a validated public record."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    storage.save_records([public_record])

    with closing(storage._connect()) as connection:
        row = connection.execute("SELECT * FROM public_records").fetchone()

    assert row["id"] == str(public_record.id)
    assert row["title"] == "School renovation"
    assert row["quality_score"] == 1.0


def test_storage_preserves_payload(tmp_path, public_record):
    """Preserve domain-specific data as JSON."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    storage.save_records([public_record])

    with closing(storage._connect()) as connection:
        row = connection.execute("SELECT payload_json FROM public_records").fetchone()

    payload = json.loads(row["payload_json"])

    assert payload["fiscal_year"] == 2025
    assert payload["amount_allocated"] == "500000.00"
    assert payload["currency"] == "USD"


def test_storage_prevents_duplicate_ids(tmp_path, public_record):
    """Avoid duplicate records across repeated writes."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    storage.save_records([public_record])
    storage.save_records([public_record])

    with closing(storage._connect()) as connection:
        count = connection.execute("SELECT COUNT(*) FROM public_records").fetchone()[0]

    assert count == 1


def test_storage_updates_existing_record(tmp_path, public_record):
    """Update an existing record using its stable identifier."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    storage.save_records([public_record])

    data = public_record.model_dump(mode="json")
    data["payload"]["amount_allocated"] = "600000.00"

    updated_record = validate_record(data)

    storage.save_records([updated_record])

    with closing(storage._connect()) as connection:
        rows = connection.execute("SELECT * FROM public_records").fetchall()

    assert len(rows) == 1

    payload = json.loads(rows[0]["payload_json"])

    assert payload["amount_allocated"] == "600000.00"


def test_storage_preserves_creation_timestamp(
    tmp_path,
    public_record,
):
    """Preserve the original creation time during updates."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    storage.save_records([public_record])

    with closing(storage._connect()) as connection:
        original = connection.execute(
            "SELECT created_at FROM public_records"
        ).fetchone()[0]

    updated_record = public_record.model_copy(
        update={"title": "Updated school renovation"}
    )

    storage.save_records([updated_record])

    with closing(storage._connect()) as connection:
        row = connection.execute("SELECT * FROM public_records").fetchone()

    assert row["created_at"] == original
    assert row["updated_at"] >= original
    assert row["title"] == "Updated school renovation"


def test_storage_handles_empty_batch(tmp_path):
    """Handle empty record collections without errors."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    storage.save_records([])

    with closing(storage._connect()) as connection:
        count = connection.execute("SELECT COUNT(*) FROM public_records").fetchone()[0]

    assert count == 0


def test_storage_persists_across_instances(
    tmp_path,
    public_record,
):
    """Preserve records across storage instances."""

    db_path = tmp_path / "opengov.db"

    first_storage = SQLiteStorage(db_path)
    first_storage.save_records([public_record])

    second_storage = SQLiteStorage(db_path)

    with closing(second_storage._connect()) as connection:
        count = connection.execute("SELECT COUNT(*) FROM public_records").fetchone()[0]

    assert count == 1


@pytest.fixture
def rejected_record():
    """Create a rejected budget record for storage testing."""

    return RejectedRecord(
        row_number=3,
        raw_record={
            "RecordID": "B003",
            "ProjectName": "Road maintenance",
            "Allocated": "-10000",
        },
        error="Allocated amount must be non-negative",
        source_id="test-storage",
        error_type="ValidationError",
        rejected_at=datetime.now(UTC),
    )


def test_storage_saves_rejected_record(
    tmp_path,
    rejected_record,
):
    """Persist a rejected record in the audit table."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    storage.save_rejected_records([rejected_record])

    with closing(storage._connect()) as connection:
        row = connection.execute("SELECT * FROM rejected_records").fetchone()

    assert row["source_id"] == "test-storage"
    assert row["row_number"] == 3
    assert row["error_type"] == "ValidationError"


def test_storage_preserves_rejected_raw_data(
    tmp_path,
    rejected_record,
):
    """Preserve the original rejected record as JSON."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    storage.save_rejected_records([rejected_record])

    with closing(storage._connect()) as connection:
        row = connection.execute(
            "SELECT raw_record_json FROM rejected_records"
        ).fetchone()

    raw_data = json.loads(row["raw_record_json"])

    assert raw_data == rejected_record.raw_record


def test_storage_preserves_rejection_metadata(
    tmp_path,
    rejected_record,
):
    """Preserve rejection messages and timestamps."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    storage.save_rejected_records([rejected_record])

    with closing(storage._connect()) as connection:
        row = connection.execute("SELECT * FROM rejected_records").fetchone()

    assert row["error"] == rejected_record.error
    assert row["rejected_at"] == (rejected_record.rejected_at.isoformat())


def test_storage_preserves_rejection_history(
    tmp_path,
    rejected_record,
):
    """Preserve repeated rejection events for auditing."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    storage.save_rejected_records([rejected_record])
    storage.save_rejected_records([rejected_record])

    with closing(storage._connect()) as connection:
        count = connection.execute("SELECT COUNT(*) FROM rejected_records").fetchone()[
            0
        ]

    assert count == 2


def test_storage_handles_empty_rejected_batch(tmp_path):
    """Handle empty rejected record collections."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    storage.save_rejected_records([])

    with closing(storage._connect()) as connection:
        count = connection.execute("SELECT COUNT(*) FROM rejected_records").fetchone()[
            0
        ]

    assert count == 0


def test_storage_retrieves_public_records(
    tmp_path,
    public_record,
):
    """Retrieve persisted records as validated models."""

    storage = SQLiteStorage(tmp_path / "opengov.db")
    storage.save_records([public_record])

    records = storage.get_records()

    assert len(records) == 1
    assert records[0] == public_record


def test_storage_filters_by_domain(
    tmp_path,
    public_record,
):
    """Retrieve records belonging to a specific domain."""

    storage = SQLiteStorage(tmp_path / "opengov.db")
    storage.save_records([public_record])

    assert len(storage.get_records(domain="budget")) == 1
    assert storage.get_records(domain="public_works") == []


def test_storage_filters_by_source(
    tmp_path,
    public_record,
):
    """Retrieve records belonging to a specific source."""

    storage = SQLiteStorage(tmp_path / "opengov.db")
    storage.save_records([public_record])

    records = storage.get_records(source_id="test-storage")

    assert len(records) == 1
    assert storage.get_records(source_id="unknown") == []


def test_storage_combines_filters(
    tmp_path,
    public_record,
):
    """Apply domain and source filters together."""

    storage = SQLiteStorage(tmp_path / "opengov.db")
    storage.save_records([public_record])

    records = storage.get_records(
        domain="budget",
        source_id="test-storage",
    )

    assert len(records) == 1

    assert (
        storage.get_records(
            domain="budget",
            source_id="unknown",
        )
        == []
    )


def test_storage_retrieves_record_by_id(
    tmp_path,
    public_record,
):
    """Retrieve a single record using its stable identifier."""

    storage = SQLiteStorage(tmp_path / "opengov.db")
    storage.save_records([public_record])

    record = storage.get_record_by_id(public_record.id)

    assert record == public_record
    assert storage.get_record_by_id("unknown") is None


def test_storage_retrieves_rejected_records(
    tmp_path,
    rejected_record,
):
    """Reconstruct persisted rejection events."""

    storage = SQLiteStorage(tmp_path / "opengov.db")
    storage.save_rejected_records([rejected_record])

    records = storage.get_rejected_records()

    assert len(records) == 1
    assert records[0] == rejected_record


def test_storage_filters_rejected_records(
    tmp_path,
    rejected_record,
):
    """Filter rejection events by source identity."""

    storage = SQLiteStorage(tmp_path / "opengov.db")
    storage.save_rejected_records([rejected_record])

    records = storage.get_rejected_records(source_id="test-storage")

    assert len(records) == 1

    assert storage.get_rejected_records(source_id="unknown") == []


def test_storage_calculates_statistics(
    tmp_path,
    public_record,
    rejected_record,
):
    """Calculate statistics from persisted records."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    storage.save_records([public_record])
    storage.save_rejected_records([rejected_record])

    statistics = storage.get_statistics()

    assert statistics["accepted_count"] == 1
    assert statistics["rejected_count"] == 1
    assert statistics["average_quality"] == 1.0


def test_storage_empty_database_statistics(tmp_path):
    """Handle statistics when no records are available."""

    storage = SQLiteStorage(tmp_path / "opengov.db")

    statistics = storage.get_statistics()

    assert statistics["accepted_count"] == 0
    assert statistics["rejected_count"] == 0
    assert statistics["average_quality"] is None
    assert storage.get_records() == []
    assert storage.get_rejected_records() == []
