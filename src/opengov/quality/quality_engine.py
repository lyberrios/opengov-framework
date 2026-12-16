from dataclasses import dataclass, field
from typing import Any

from opengov.schemas.base import PublicRecord


@dataclass
class QualityReport:
    """Store the results of a data quality assessment."""

    completeness: float
    consistency: float | None
    overall_score: float
    missing_fields: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class DataQualityEngine:
    """Evaluate the quality of validated public records."""

    COMPLETENESS_WEIGHT = 0.7
    CONSISTENCY_WEIGHT = 0.3

    @staticmethod
    def _is_present(value: Any) -> bool:
        """Determine whether a field contains a meaningful value."""

        if value is None:
            return False

        if isinstance(value, str):
            return bool(value.strip())

        return True

    def evaluate(self, record: PublicRecord) -> QualityReport:
        """Evaluate completeness and consistency."""

        if record.domain != "budget":
            raise ValueError(f"Unsupported quality domain: {record.domain}")

        # Define the expected fields for budget records.
        expected_fields = {
            "external_id": record.external_id,
            "title": record.title,
            "location": record.location,
            "fiscal_year": record.payload.get("fiscal_year"),
            "category": record.payload.get("category"),
            "subcategory": record.payload.get("subcategory"),
            "amount_allocated": record.payload.get("amount_allocated"),
            "amount_executed": record.payload.get("amount_executed"),
            "currency": record.payload.get("currency"),
        }

        # Identify missing values.
        missing_fields = [
            name
            for name, value in expected_fields.items()
            if not self._is_present(value)
        ]

        # Calculate the completeness score.
        completeness = (len(expected_fields) - len(missing_fields)) / len(
            expected_fields
        )

        warnings = []

        allocated = record.payload.get("amount_allocated")
        executed = record.payload.get("amount_executed")

        # Evaluate budget consistency when both amounts exist.
        consistency = None

        if allocated is not None and executed is not None:
            if executed > allocated:
                consistency = 0.0
                warnings.append("Executed amount exceeds allocated amount")
            else:
                consistency = 1.0

        # Calculate the overall score using available dimensions.
        if consistency is None:
            overall_score = completeness
        else:
            overall_score = (
                self.COMPLETENESS_WEIGHT * completeness
                + self.CONSISTENCY_WEIGHT * consistency
            )

        return QualityReport(
            completeness=round(completeness, 4),
            consistency=consistency,
            overall_score=round(overall_score, 4),
            missing_fields=missing_fields,
            warnings=warnings,
        )
