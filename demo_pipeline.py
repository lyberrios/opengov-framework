from opengov.connectors.csv_connector import CSVConnector
from opengov.pipeline.etl import ETLPipeline
from opengov.transformers.mapping_loader import load_mapping
from opengov.transformers.record_transformer import RecordTransformer


def main() -> None:
    connector = CSVConnector("data/samples/budget_sample.csv")
    mapping = load_mapping("configs/mappings/budget_csv.yaml")
    transformer = RecordTransformer(mapping)

    pipeline = ETLPipeline(connector, transformer)
    result = pipeline.run()

    # Display pipeline processing statistics.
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
        print(f"\nAverage quality: {average_quality:.2%}")


if __name__ == "__main__":
    main()
