import json
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

# Keep the namespace stable across framework executions.
OPENGOV_NAMESPACE = uuid5(
    NAMESPACE_URL,
    "urn:opengov-framework:public-records:v1",
)


def generate_record_id(
    domain: str,
    source_id: str,
    external_id: str | None = None,
    fallback_data: dict[str, Any] | None = None,
) -> UUID:
    """Generate a deterministic identifier for a public record."""

    if not domain.strip() or not source_id.strip():
        raise ValueError("Domain and source ID must not be empty")

    identity = {
        "domain": domain.strip(),
        "source_id": source_id.strip(),
    }

    if external_id and external_id.strip():
        # Prefer a stable identifier provided by the source.
        identity["external_id"] = external_id.strip()

    elif fallback_data:
        # Use normalized record content when no ID is available.
        identity["content"] = fallback_data

    else:
        raise ValueError("An external ID or fallback data is required")

    # Serialize the identity consistently.
    canonical_identity = json.dumps(
        identity,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    )

    return uuid5(
        OPENGOV_NAMESPACE,
        canonical_identity,
    )
