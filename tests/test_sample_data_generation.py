import runpy
from pathlib import Path

import pytest

from opengov.connectors.excel_connector import ExcelConnector
from opengov.connectors.sqlite_connector import SQLiteConnector
from opengov.pipeline.etl import ETLPipeline
from opengov.transformers.mapping_loader import load_mapping
from opengov.transformers.record_transformer import RecordTransformer

ROOT = Path(__file__).resolve().parents[1]
MAPPINGS = ROOT / "configs" / "mappings"
GENERATOR = ROOT / "scripts" / "generate_sample_data.py"


def test_sample_data_reproducibility(tmp_path, monkeypatch):
    """Verify reproducible generation and integration of sample data."""

    # Load the generator without executing its main entry point.
    namespace = runpy.run_path(str(GENERATOR))
    main = namespace["main"]

    # Redirect generated files to an isolated temporary directory.
    samples = tmp_path / "samples"
    monkeypatch.setitem(main.__globals__, "SAMPLES", samples)

    excel_path = samples / "budget_health.xlsx"
    sqlite_path = samples / "budget_transport.sqlite"

    # Verify that the source files do not exist before generation.
    assert not excel_path.exists()
    assert not sqlite_path.exists()

    # Generate and regenerate the datasets.
    for _ in range(2):
        main()

        assert excel_path.is_file()
        assert sqlite_path.is_file()

        sources = [
            (
                ExcelConnector(
                    excel_path,
                    sheet_name="Budget",
                ),
                MAPPINGS / "budget_excel.yaml",
                {"H001", "H002", "H003"},
            ),
            (
                SQLiteConnector(
                    sqlite_path,
                    query="SELECT * FROM transport_budget",
                ),
                MAPPINGS / "budget_sqlite.yaml",
                {"T001", "T002", "T003"},
            ),
        ]

        total_processed = 0
        total_accepted = 0
        total_rejected = 0

        # Verify compatibility with the existing integration pipeline.
        for connector, mapping_path, expected_ids in sources:
            mapping = load_mapping(mapping_path)
            transformer = RecordTransformer(mapping)
            pipeline = ETLPipeline(connector, transformer)

            result = pipeline.run()

            assert result.total_records == 4
            assert result.accepted_count == 3
            assert result.rejected_count == 1

            actual_ids = {record.external_id for record in result.accepted_records}

            assert actual_ids == expected_ids

            for record in result.accepted_records:
                assert record.domain == "budget"
                assert record.quality_score == pytest.approx(1.0)

            for rejection in result.rejected_records:
                assert rejection.error_type == "ValidationError"

            total_processed += result.total_records
            total_accepted += result.accepted_count
            total_rejected += result.rejected_count

        # Verify consolidated generation and integration results.
        assert total_processed == 8
        assert total_accepted == 6
        assert total_rejected == 2
