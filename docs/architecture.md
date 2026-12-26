# System Architecture

OpenGov follows a modular, configuration-driven architecture that separates data extraction, transformation, validation, quality assessment and persistence.

![System Architecture](img/architecture.svg)

## Extraction Layer

The extraction layer provides independent connectors for CSV, Excel and SQLite. Each connector converts source data into a collection of records without modifying the original source.

SQLite source databases are accessed in read-only mode.

## Configuration Layer

YAML configuration files define the relationship between source-specific fields and the unified data model.

This approach allows institutions with different naming conventions and data structures to integrate their datasets without implementing a separate transformation pipeline for each source.

## Transformation and Validation

The `RecordTransformer` converts extracted records into a common representation. Pydantic schemas and the domain registry enforce structural and domain-specific validation rules.

The current implementation supports the budget domain.

## Data Quality

Accepted records receive a quality score based on predefined assessment rules. Records that fail validation are retained separately for auditing.

Quality scores describe compliance with configured rules rather than factual accuracy.

## Persistence

Validated records and rejection events are stored in SQLite.

Deterministic identifiers and UPSERT operations prevent duplicate accepted records when the same source data is processed repeatedly. Rejection events are retained as historical audit records.

## Monitoring

The Streamlit dashboard provides access to stored records, budget allocations, quality indicators and rejection events.

Records can be filtered by domain, source and search criteria.

## Design Decisions

- Modular connectors separate extraction from transformation.
- External YAML mappings reduce source-specific code changes.
- Domain schemas support future extensions.
- Local SQLite storage avoids the need for a dedicated database server.
- Automated tests verify component behaviour, integration and functional reproducibility.

The architecture prioritises simplicity and low infrastructure requirements. Distributed processing and large-scale performance have not yet been evaluated.