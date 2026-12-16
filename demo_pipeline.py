from opengov.connectors.csv_connector import CSVConnector
from opengov.pipeline.etl import ETLPipeline
from opengov.transformers.mapping_loader import load_mapping
from opengov.transformers.record_transformer import RecordTransformer


def main() -> None:
    # Configure the data source.
    connector = CSVConnector("data/samples/budget_sample.csv")

    # Load semantic mapping rules.
    mapping = load_mapping("configs/mappings/budget_csv.yaml")

    # Initialize the transformer and pipeline.
    transformer = RecordTransformer(mapping)
    pipeline = ETLPipeline(connector, transformer)

    # Execute the pipeline.
    result = pipeline.run()

    # Display processing statistics.
    print("Total:", result.total_records)
    print("Accepted:", result.accepted_count)
    print("Rejected:", result.rejected_count)
    print("Success rate:", result.success_rate)


if __name__ == "__main__":
    main()
