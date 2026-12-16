from datetime import UTC, datetime

from opengov.connectors.base import BaseConnector
from opengov.pipeline.models import PipelineResult, RejectedRecord
from opengov.transformers.record_transformer import RecordTransformer


class ETLPipeline:
    """Coordinate public data extraction and transformation."""

    def __init__(
        self,
        connector: BaseConnector,
        transformer: RecordTransformer,
    ) -> None:
        self.connector = connector
        self.transformer = transformer

    def run(self) -> PipelineResult:
        """Execute the pipeline and return processing results."""

        # Extract raw records from the configured source.
        raw_records = self.connector.extract()

        # Use a consistent extraction timestamp for the batch.
        fetched_at = datetime.now(UTC)

        result = PipelineResult(source_id=self.transformer.mapping.source.source_id)

        # Process each record independently.
        for row_number, raw_record in enumerate(
            raw_records,
            start=1,
        ):
            try:
                record = self.transformer.transform(
                    raw_record,
                    fetched_at=fetched_at,
                )

                # Collect successfully validated records.
                result.accepted_records.append(record)

            except ValueError as error:
                # Preserve rejected records for further inspection.
                result.rejected_records.append(
                    RejectedRecord(
                        row_number=row_number,
                        raw_record=raw_record.copy(),
                        error=str(error),
                    )
                )

        return result
