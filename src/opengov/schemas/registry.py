from typing import Any

from pydantic import BaseModel

from opengov.schemas.base import PublicRecord
from opengov.schemas.budget import BudgetPayload

# Maps each supported domain to its validation schema.
DOMAIN_SCHEMAS: dict[str, type[BaseModel]] = {
    "budget": BudgetPayload,
}


def validate_payload(
    domain: str,
    payload: dict[str, Any],
) -> BaseModel:
    """Validate a payload using its domain-specific schema."""
    schema = DOMAIN_SCHEMAS.get(domain)

    if schema is None:
        raise ValueError(f"Unsupported domain: {domain}")
    return schema.model_validate(payload)


def validate_record(
    data: dict[str, Any],
) -> PublicRecord:
    """Validate both the common schema and domain payload."""
    # First, validate the common record structure.
    record = PublicRecord.model_validate(data)

    # Then, validate the domain-specific fields.
    validated_payload = validate_payload(
        record.domain,
        record.payload,
    )

    # Return a record containing the normalized payload.
    return record.model_copy(update={"payload": validated_payload.model_dump()})
