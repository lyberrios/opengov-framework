from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from opengov.schemas.base import PublicRecord


@dataclass
class RejectedRecord:
    """Represent a record that failed transformation or validation."""

    row_number: int
    raw_record: dict[str, Any]
    error: str
    source_id: str
    error_type: str
    rejected_at: datetime


@dataclass
class PipelineResult:
    """Store the results of an ETL pipeline execution."""

    source_id: str

    accepted_records: list[PublicRecord] = field(default_factory=list)

    rejected_records: list[RejectedRecord] = field(default_factory=list)

    @property
    def total_records(self) -> int:
        """Return the total number of processed records."""

        return self.accepted_count + self.rejected_count

    @property
    def accepted_count(self) -> int:
        """Return the number of successfully processed records."""

        return len(self.accepted_records)

    @property
    def rejected_count(self) -> int:
        """Return the number of rejected records."""

        return len(self.rejected_records)

    @property
    def success_rate(self) -> float:
        """Calculate the percentage of accepted records."""

        if self.total_records == 0:
            return 0.0

        return (self.accepted_count / self.total_records) * 100
