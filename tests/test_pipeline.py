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
