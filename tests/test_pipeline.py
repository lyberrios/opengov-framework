import pytest

from opengov.connectors.csv_connector import CSVConnector
from opengov.pipeline.etl import ETLPipeline
from opengov.transformers.mapping_loader import load_mapping
from opengov.transformers.record_transformer import RecordTransformer


@pytest.fixture
def mapping_file(tmp_path):
    """Create a temporary YAML mapping configuration."""

    path = tmp_path / "mapping.yaml"

    path.write_text(
        """
source:
  source_id: test-pipeline
  source_name: Test Budget
  organization: Test Ministry
  original_format: csv

domain: budget

common_fields:
  external_id: RecordID
  title: ProjectName

payload_fields:
  fiscal_year: Year
  category: Department
  amount_allocated: Allocated
  currency: Currency
""",
        encoding="utf-8",
    )

    return path


@pytest.fixture
def csv_file(tmp_path):
    """Create a dataset containing valid and invalid records."""

    path = tmp_path / "budget.csv"

    path.write_text(
        "RecordID,ProjectName,Year,Department,Allocated,Currency\n"
        "B001,School renovation,2025,Education,500000,USD\n"
        "B002,Hospital equipment,2025,Health,-10000,USD\n"
        "B003,Digital classrooms,2025,Education,250000,USD\n",
        encoding="utf-8",
    )

    return path


def create_pipeline(csv_path, mapping_path):
    """Assemble a pipeline using real project components."""

    connector = CSVConnector(csv_path)
    mapping = load_mapping(mapping_path)
    transformer = RecordTransformer(mapping)

    return ETLPipeline(connector, transformer)


def test_pipeline_processes_records(csv_file, mapping_file):
    """Process valid and invalid records in the same batch."""

    pipeline = create_pipeline(csv_file, mapping_file)
    result = pipeline.run()

    assert result.total_records == 3
    assert result.accepted_count == 2
    assert result.rejected_count == 1


def test_pipeline_success_rate(csv_file, mapping_file):
    """Calculate the correct processing success rate."""

    pipeline = create_pipeline(csv_file, mapping_file)
    result = pipeline.run()

    assert result.success_rate == pytest.approx(66.6666666667)


def test_pipeline_preserves_rejected_record(
    csv_file,
    mapping_file,
):
    """Preserve the original record and its error."""

    pipeline = create_pipeline(csv_file, mapping_file)
    result = pipeline.run()

    rejected = result.rejected_records[0]

    assert rejected.row_number == 2
    assert rejected.raw_record["RecordID"] == "B002"
    assert rejected.raw_record["Allocated"] == "-10000"
    assert rejected.error


def test_pipeline_continues_after_error(
    csv_file,
    mapping_file,
):
    """Continue processing after rejecting an invalid record."""

    pipeline = create_pipeline(csv_file, mapping_file)
    result = pipeline.run()

    accepted_ids = [record.external_id for record in result.accepted_records]

    assert accepted_ids == ["B001", "B003"]


def test_pipeline_empty_dataset(tmp_path, mapping_file):
    """Handle a dataset containing headers but no records."""

    path = tmp_path / "empty.csv"

    path.write_text(
        "RecordID,ProjectName,Year,Department,Allocated,Currency\n",
        encoding="utf-8",
    )

    pipeline = create_pipeline(path, mapping_file)
    result = pipeline.run()

    assert result.total_records == 0
    assert result.accepted_count == 0
    assert result.rejected_count == 0
    assert result.success_rate == 0.0


def test_pipeline_preserves_source(csv_file, mapping_file):
    """Preserve source identity and batch extraction time."""

    pipeline = create_pipeline(csv_file, mapping_file)
    result = pipeline.run()

    assert result.source_id == "test-pipeline"

    for record in result.accepted_records:
        assert record.source.source_id == "test-pipeline"

    timestamps = {record.source.fetched_at for record in result.accepted_records}

    assert len(timestamps) == 1


def test_pipeline_independent_runs(csv_file, mapping_file):
    """Ensure separate executions do not share result lists."""

    pipeline = create_pipeline(csv_file, mapping_file)

    first_result = pipeline.run()
    second_result = pipeline.run()

    assert first_result.total_records == 3
    assert second_result.total_records == 3

    assert first_result.accepted_records is not second_result.accepted_records


def test_pipeline_missing_source(tmp_path, mapping_file):
    """Propagate extraction failures to the caller."""

    pipeline = create_pipeline(
        tmp_path / "missing.csv",
        mapping_file,
    )

    with pytest.raises(FileNotFoundError):
        pipeline.run()


@pytest.fixture
def quality_mapping_file(tmp_path):
    """Create a mapping containing all expected quality fields."""

    path = tmp_path / "quality_mapping.yaml"

    path.write_text(
        """
source:
  source_id: test-quality-pipeline
  source_name: Quality Test Budget
  organization: Test Ministry
  original_format: csv

domain: budget

common_fields:
  external_id: RecordID
  title: ProjectName
  location: Region

payload_fields:
  fiscal_year: Year
  category: Department
  subcategory: Subcategory
  amount_allocated: Allocated
  amount_executed: Executed
  currency: Currency
""",
        encoding="utf-8",
    )

    return path


@pytest.fixture
def quality_csv_file(tmp_path):
    """Create records representing different quality scenarios."""

    path = tmp_path / "quality_budget.csv"

    path.write_text(
        "RecordID,ProjectName,Region,Year,Department,"
        "Subcategory,Allocated,Executed,Currency\n"
        "B001,School renovation,District A,2025,Education,"
        "Infrastructure,500000,320000,USD\n"
        "B002,Hospital equipment,,2025,Health,"
        "Equipment,300000,180000,USD\n"
        "B003,Road maintenance,District C,2025,Transport,"
        "Infrastructure,200000,250000,USD\n"
        "B004,Public housing,District D,2025,Housing,"
        "Construction,-10000,5000,USD\n",
        encoding="utf-8",
    )

    return path


def test_pipeline_assigns_quality_score(
    quality_csv_file,
    quality_mapping_file,
):
    """Assign a valid quality score to every accepted record."""

    pipeline = create_pipeline(
        quality_csv_file,
        quality_mapping_file,
    )
    result = pipeline.run()

    assert result.accepted_count == 3

    for record in result.accepted_records:
        assert record.quality_score is not None
        assert 0 <= record.quality_score <= 1


def test_pipeline_complete_record_quality(
    quality_csv_file,
    quality_mapping_file,
):
    """Assign a perfect score to a complete consistent record."""

    pipeline = create_pipeline(
        quality_csv_file,
        quality_mapping_file,
    )
    result = pipeline.run()

    record = next(
        record for record in result.accepted_records if record.external_id == "B001"
    )

    assert record.quality_score == 1.0


def test_pipeline_incomplete_record_quality(
    quality_csv_file,
    quality_mapping_file,
):
    """Assign a lower score when expected information is missing."""

    pipeline = create_pipeline(
        quality_csv_file,
        quality_mapping_file,
    )
    result = pipeline.run()

    record = next(
        record for record in result.accepted_records if record.external_id == "B002"
    )

    expected_score = 0.7 * (8 / 9) + 0.3

    assert record.location is None
    assert record.quality_score == pytest.approx(
        expected_score,
        abs=0.0001,
    )


def test_pipeline_accepts_quality_warning(
    quality_csv_file,
    quality_mapping_file,
):
    """Accept valid records with budget consistency warnings."""

    pipeline = create_pipeline(
        quality_csv_file,
        quality_mapping_file,
    )
    result = pipeline.run()

    record = next(
        record for record in result.accepted_records if record.external_id == "B003"
    )

    assert record.quality_score == pytest.approx(0.7)
    assert result.accepted_count == 3


def test_pipeline_rejects_invalid_records(
    quality_csv_file,
    quality_mapping_file,
):
    """Reject invalid records before quality evaluation."""

    pipeline = create_pipeline(
        quality_csv_file,
        quality_mapping_file,
    )
    result = pipeline.run()

    assert result.rejected_count == 1
    assert result.rejected_records[0].raw_record["RecordID"] == "B004"

    accepted_ids = [record.external_id for record in result.accepted_records]

    assert "B004" not in accepted_ids


def test_rejected_record_source_id(csv_file, mapping_file):
    """Preserve the source identity of rejected records."""

    pipeline = create_pipeline(csv_file, mapping_file)
    result = pipeline.run()

    rejected = result.rejected_records[0]

    assert rejected.source_id == "test-pipeline"
    assert rejected.source_id == result.source_id


def test_rejected_record_error_type(csv_file, mapping_file):
    """Preserve the validation exception type."""

    pipeline = create_pipeline(csv_file, mapping_file)
    result = pipeline.run()

    rejected = result.rejected_records[0]

    assert rejected.error_type == "ValidationError"


def test_rejected_record_timestamp(csv_file, mapping_file):
    """Record the rejection time using a UTC timestamp."""

    from datetime import UTC, datetime

    pipeline = create_pipeline(csv_file, mapping_file)

    before = datetime.now(UTC)
    result = pipeline.run()
    after = datetime.now(UTC)

    rejected = result.rejected_records[0]

    assert rejected.rejected_at.tzinfo == UTC
    assert before <= rejected.rejected_at <= after


def test_rejected_record_mapping_error(tmp_path, mapping_file):
    """Identify transformation errors caused by missing columns."""

    path = tmp_path / "missing_column.csv"

    path.write_text(
        "RecordID,ProjectName,Year,Department,Allocated\n"
        "B001,School renovation,2025,Education,500000\n",
        encoding="utf-8",
    )

    pipeline = create_pipeline(path, mapping_file)
    result = pipeline.run()

    assert result.accepted_count == 0
    assert result.rejected_count == 1

    rejected = result.rejected_records[0]

    assert rejected.error_type == "ValueError"
    assert "Currency" in rejected.error


def test_rejection_metadata_preserves_original_data(
    csv_file,
    mapping_file,
):
    """Ensure diagnostic metadata does not alter source data."""

    pipeline = create_pipeline(csv_file, mapping_file)
    result = pipeline.run()

    rejected = result.rejected_records[0]

    assert rejected.raw_record == {
        "RecordID": "B002",
        "ProjectName": "Hospital equipment",
        "Year": "2025",
        "Department": "Health",
        "Allocated": "-10000",
        "Currency": "USD",
    }
