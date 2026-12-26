from pathlib import Path

from opengov.connectors.base import BaseConnector
from opengov.connectors.csv_connector import CSVConnector
from opengov.connectors.excel_connector import ExcelConnector
from opengov.connectors.sqlite_connector import SQLiteConnector
from opengov.pipeline.etl import ETLPipeline
from opengov.storage.sqlite_storage import SQLiteStorage
from opengov.transformers.mapping_loader import load_mapping
from opengov.transformers.record_transformer import RecordTransformer

ROOT = Path(__file__).resolve().parent
SAMPLES = ROOT / "data" / "samples"
MAPPINGS = ROOT / "configs" / "mappings"
DATABASE = ROOT / "data" / "opengov.db"


def process_source(
    name: str,
    connector: BaseConnector,
    mapping_path: Path,
    storage: SQLiteStorage,
) -> tuple[int, int, int]:
    """Process, validate, and persist records from a single source."""

    # Load the source-specific semantic mapping.
    mapping = load_mapping(mapping_path)
    transformer = RecordTransformer(mapping)

    # Execute the existing ETL pipeline.
    pipeline = ETLPipeline(connector, transformer)
    result = pipeline.run()

    # Persist validated records and rejection events.
    storage.save_records(result.accepted_records)
    storage.save_rejected_records(result.rejected_records)

    # Display source-level processing statistics.
    print(f"\n--- {name} ---")
    print("Processed:", result.total_records)
    print("Accepted:", result.accepted_count)
    print("Rejected:", result.rejected_count)

    success_rate = (
        result.accepted_count / result.total_records if result.total_records else 0.0
    )

    print(f"Success rate: {success_rate:.2%}")

    # Calculate source-level data quality.
    scores = [
        record.quality_score
        for record in result.accepted_records
        if record.quality_score is not None
    ]

    if scores:
        average_quality = sum(scores) / len(scores)
        print(f"Average quality: {average_quality:.2%}")

    # Display rejected records for source-level auditing.
    if result.rejected_records:
        print("\nRejected records:")

        for record in result.rejected_records:
            print(f"Row: {record.row_number} | Error type: {record.error_type}")

    return (
        result.total_records,
        result.accepted_count,
        result.rejected_count,
    )


def main() -> None:
    """Demonstrate interoperability across heterogeneous data sources."""

    print("=" * 60)
    print("OpenGov Framework")
    print("Multi-source Interoperability Demonstration")
    print("=" * 60)

    # Initialize the unified storage destination.
    storage = SQLiteStorage(DATABASE)

    # Configure heterogeneous public budget data sources.
    sources = [
        (
            "CSV - Ministry of Education",
            CSVConnector(SAMPLES / "budget_sample.csv"),
            MAPPINGS / "budget_csv.yaml",
        ),
        (
            "Excel - Municipal Government",
            ExcelConnector(
                SAMPLES / "budget_health.xlsx",
                sheet_name="Budget",
            ),
            MAPPINGS / "budget_excel.yaml",
        ),
        (
            "SQLite - Ministry of Finance",
            SQLiteConnector(
                SAMPLES / "budget_transport.sqlite",
                query="SELECT * FROM transport_budget",
            ),
            MAPPINGS / "budget_sqlite.yaml",
        ),
    ]

    total_processed = 0
    total_accepted = 0
    total_rejected = 0

    # Process each source using the same integration workflow.
    for name, connector, mapping_path in sources:
        processed, accepted, rejected = process_source(
            name,
            connector,
            mapping_path,
            storage,
        )

        total_processed += processed
        total_accepted += accepted
        total_rejected += rejected

    # Calculate consolidated batch statistics.
    overall_success_rate = total_accepted / total_processed if total_processed else 0.0

    print("\n" + "=" * 60)
    print("Consolidated Integration Report")
    print("=" * 60)

    print("Integrated sources:", len(sources))
    print("Total processed:", total_processed)
    print("Total accepted:", total_accepted)
    print("Total rejected:", total_rejected)
    print(f"Overall success rate: {overall_success_rate:.2%}")

    # Retrieve database-wide statistics.
    statistics = storage.get_statistics()

    print("\n--- Unified Storage Report ---")
    print("Database:", DATABASE.relative_to(ROOT))
    print("Stored public records:", statistics["accepted_count"])
    print("Stored rejection events:", statistics["rejected_count"])

    average_quality = statistics["average_quality"]

    if average_quality is not None:
        print(f"Average stored quality: {average_quality:.2%}")

    # Display records from all integrated sources.
    print("\n--- Unified Public Records ---")

    for record in storage.get_records(domain="budget"):
        print(
            f"{record.source.source_id} | "
            f"{record.external_id} | "
            f"{record.title} | "
            f"{record.payload['amount_allocated']} "
            f"{record.payload['currency']}"
        )

    print("\nMulti-source integration completed successfully.")


if __name__ == "__main__":
    main()
