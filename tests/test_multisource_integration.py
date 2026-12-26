from collections import Counter
from pathlib import Path

import pytest

from opengov.connectors.csv_connector import CSVConnector
from opengov.connectors.excel_connector import ExcelConnector
from opengov.connectors.sqlite_connector import SQLiteConnector
from opengov.pipeline.etl import ETLPipeline
from opengov.storage.sqlite_storage import SQLiteStorage
from opengov.transformers.mapping_loader import load_mapping
from opengov.transformers.record_transformer import RecordTransformer

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "samples"
MAPPINGS = ROOT / "configs" / "mappings"


@pytest.fixture
def sources():
    """Configure the three heterogeneous budget data sources."""

    return [
        (
            CSVConnector(SAMPLES / "budget_sample.csv"),
            MAPPINGS / "budget_csv.yaml",
        ),
        (
            ExcelConnector(
                SAMPLES / "budget_health.xlsx",
                sheet_name="Budget",
            ),
            MAPPINGS / "budget_excel.yaml",
        ),
        (
            SQLiteConnector(
                SAMPLES / "budget_transport.sqlite",
                query="SELECT * FROM transport_budget",
            ),
            MAPPINGS / "budget_sqlite.yaml",
        ),
    ]


@pytest.fixture
def results(sources):
    """Execute the ETL pipeline for every configured source."""

    batches = []

    for connector, mapping_path in sources:
        mapping = load_mapping(mapping_path)
        transformer = RecordTransformer(mapping)
        pipeline = ETLPipeline(connector, transformer)

        batches.append(pipeline.run())

    return batches


@pytest.fixture
def storage(tmp_path):
    """Create an isolated temporary storage database."""

    return SQLiteStorage(tmp_path / "integration_test.db")


def persist_results(storage, results):
    """Persist accepted records and rejection events."""

    for result in results:
        storage.save_records(result.accepted_records)
        storage.save_rejected_records(result.rejected_records)


def test_csv_integration(results):
    """Verify CSV extraction, transformation, and validation."""

    result = results[0]

    assert result.total_records == 6
    assert result.accepted_count == 4
    assert result.rejected_count == 2


def test_excel_integration(results):
    """Verify Excel extraction, transformation, and validation."""

    result = results[1]

    assert result.total_records == 4
    assert result.accepted_count == 3
    assert result.rejected_count == 1


def test_sqlite_integration(results):
    """Verify SQLite extraction, transformation, and validation."""

    result = results[2]

    assert result.total_records == 4
    assert result.accepted_count == 3
    assert result.rejected_count == 1


def test_consolidated_statistics(results):
    """Verify consolidated processing statistics."""

    processed = sum(result.total_records for result in results)
    accepted = sum(result.accepted_count for result in results)
    rejected = sum(result.rejected_count for result in results)

    assert processed == 14
    assert accepted == 10
    assert rejected == 4

    assert accepted / processed == pytest.approx(10 / 14)


def test_unified_data_model(results):
    """Verify that all accepted records use the unified schema."""

    records = [record for result in results for record in result.accepted_records]

    required_fields = {
        "fiscal_year",
        "category",
        "amount_allocated",
        "currency",
    }

    assert len(records) == 10

    for record in records:
        assert record.domain == "budget"
        assert required_fields.issubset(record.payload)
        assert record.source.source_id
        assert record.external_id


def test_multisource_quality(results):
    """Verify quality scores across integrated sources."""

    records = [record for result in results for record in result.accepted_records]

    assert all(record.quality_score is not None for record in records)

    scores = {record.external_id: record.quality_score for record in records}

    assert scores["B006"] == pytest.approx(2 / 3, abs=1e-4)

    for external_id, score in scores.items():
        if external_id != "B006":
            assert score == pytest.approx(1.0)

    average_quality = sum(scores.values()) / len(scores)

    assert average_quality == pytest.approx(29 / 30, abs=1e-4)


def test_unified_storage(storage, results):
    """Verify persistence of records from all three sources."""

    persist_results(storage, results)

    records = storage.get_records(domain="budget")

    source_counts = Counter(record.source.source_id for record in records)

    assert len(records) == 10

    assert source_counts == {
        "budget-csv-001": 4,
        "budget-excel-001": 3,
        "budget-sqlite-001": 3,
    }

    statistics = storage.get_statistics()

    assert statistics["accepted_count"] == 10
    assert statistics["rejected_count"] == 4
    assert statistics["average_quality"] == pytest.approx(29 / 30, abs=1e-4)


def test_rejection_audit(storage, results):
    """Verify that rejected records are retained for auditing."""

    persist_results(storage, results)

    rejections = storage.get_rejected_records()

    source_counts = Counter(record.source_id for record in rejections)

    assert len(rejections) == 4

    assert source_counts == {
        "budget-csv-001": 2,
        "budget-excel-001": 1,
        "budget-sqlite-001": 1,
    }

    expected_rejections = {
        ("budget-csv-001", 3),
        ("budget-csv-001", 5),
        ("budget-excel-001", 4),
        ("budget-sqlite-001", 4),
    }

    actual_rejections = {(record.source_id, record.row_number) for record in rejections}

    assert actual_rejections == expected_rejections

    for record in rejections:
        assert record.error
        assert record.error_type == "ValidationError"


def test_multisource_upsert(storage, sources, results):
    """Verify that repeated integration does not duplicate records."""

    persist_results(storage, results)

    initial_ids = {record.id for record in storage.get_records()}

    # Execute a new ETL cycle using the same source data.
    for connector, mapping_path in sources:
        mapping = load_mapping(mapping_path)
        transformer = RecordTransformer(mapping)
        pipeline = ETLPipeline(connector, transformer)

        result = pipeline.run()

        storage.save_records(result.accepted_records)
        storage.save_rejected_records(result.rejected_records)

    final_records = storage.get_records()

    final_ids = {record.id for record in final_records}

    assert len(final_records) == 10
    assert initial_ids == final_ids

    statistics = storage.get_statistics()

    assert statistics["accepted_count"] == 10
    assert statistics["rejected_count"] == 8


def test_existing_record_update(storage, results):
    """Verify that an existing record can be updated without duplication."""

    persist_results(storage, results)

    original = results[0].accepted_records[0]

    updated = original.model_copy(update={"title": "Updated budget project"})

    storage.save_records([updated])

    records = storage.get_records()

    matching_records = [record for record in records if record.id == original.id]

    assert len(records) == 10
    assert len(matching_records) == 1
    assert matching_records[0].title == "Updated budget project"
    assert matching_records[0].id == original.id
