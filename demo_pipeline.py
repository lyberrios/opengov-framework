from opengov.connectors.csv_connector import CSVConnector
from opengov.pipeline.etl import ETLPipeline
from opengov.storage.sqlite_storage import SQLiteStorage
from opengov.transformers.mapping_loader import load_mapping
from opengov.transformers.record_transformer import RecordTransformer


def main() -> None:
    # Configure the data source and semantic mapping.
    connector = CSVConnector("data/samples/budget_sample.csv")
    mapping = load_mapping("configs/mappings/budget_csv.yaml")
    transformer = RecordTransformer(mapping)

    pipeline = ETLPipeline(connector, transformer)
    result = pipeline.run()

    # Display pipeline processing statistics.
    print("--- ETL Processing Report ---")
    print("Total:", result.total_records)
    print("Accepted:", result.accepted_count)
    print("Rejected:", result.rejected_count)
    print("Success rate:", result.success_rate)

    # Display individual record quality scores.
    print("\n--- Data Quality Report ---")

    for record in result.accepted_records:
        if record.quality_score is not None:
            print(
                f"{record.external_id} | "
                f"{record.title} | "
                f"Quality: {record.quality_score:.2%}"
            )

    # Calculate the average quality of accepted records.
    scores = [
        record.quality_score
        for record in result.accepted_records
        if record.quality_score is not None
    ]

    if scores:
        average_quality = sum(scores) / len(scores)
        print(f"\nCurrent batch average quality: {average_quality:.2%}")

    # Initialize persistent storage.
    storage = SQLiteStorage("data/opengov.db")

    # Persist accepted records and rejection events.
    storage.save_records(result.accepted_records)
    storage.save_rejected_records(result.rejected_records)

    print("\n--- Storage Report ---")
    print("Database: data/opengov.db")
    print("Records saved successfully.")

    # Retrieve statistics from persistent storage.
    statistics = storage.get_statistics()

    print("Stored public records:", statistics["accepted_count"])
    print("Stored rejection events:", statistics["rejected_count"])

    average_quality = statistics["average_quality"]

    if average_quality is not None:
        print(f"Average stored quality: {average_quality:.2%}")

    # Retrieve validated records from the database.
    print("\n--- Retrieved Public Records ---")

    for record in storage.get_records(domain="budget"):
        print(
            f"{record.external_id} | "
            f"{record.title} | "
            f"{record.payload['amount_allocated']} "
            f"{record.payload['currency']}"
        )

    # Retrieve rejection events for auditing.
    print("\n--- Rejection Audit Report ---")

    for record in storage.get_rejected_records():
        print(
            f"Source: {record.source_id} | "
            f"Row: {record.row_number} | "
            f"Error type: {record.error_type}"
        )

    print("\nPipeline completed successfully.")


if __name__ == "__main__":
    main()
