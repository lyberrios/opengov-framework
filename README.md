# OpenGov Framework: Bridging Fragmented Public Data

OpenGov is a Python-based interoperability framework designed to integrate fragmented public data from heterogeneous sources into a unified data model.

The project explores how configuration-driven data integration can support public institutions operating with limited digital infrastructure, without requiring changes to their existing data systems.

## Features

- Data extraction from CSV, Excel and SQLite.
- Source-specific field mappings through YAML configuration.
- Unified data schemas and validation.
- Rule-based data quality assessment.
- Persistent storage with duplicate prevention.
- Rejection logging and traceability.
- Interactive monitoring dashboard.

## Installation

Requires Python 3.11 or later.

```bash
python -m venv .venv
```

Activate the virtual environment and install the dependencies:

```bash
python -m pip install -e ".[dev]"
```

## Usage

Generate the synthetic datasets:

```bash
python scripts/generate_sample_data.py
```

Run the multi-source integration:

```bash
python demo_multisource.py
```

Launch the dashboard:

```bash
python -m streamlit run dashboard/app.py
```

## Evaluation

The current implementation was evaluated using synthetic budget datasets representing three public institutions.

| Metric | Result |
|---|---:|
| Integrated sources | 3 |
| Processed records | 14 |
| Accepted records | 10 |
| Rejected records | 4 |
| Acceptance rate | 71.43% |
| Average quality score | 96.67% |
| Automated tests passed | 109 |

Invalid records were intentionally included to evaluate validation and rejection handling. Repeated processing of the same datasets did not produce duplicate accepted records.

## Architecture

![OpenGov Framework Architecture](docs/img/OpenGov.drawio.svg)

## Testing

```bash
python -m pytest -v
```

```bash
python -m ruff check .
```
## Dashboard

![OpenGov Dashboard](docs/img/dashboard.jpg)

## Limitations

The current version focuses on budget data and uses synthetic datasets. Large-scale performance, real-world institutional integration and additional public data domains remain subjects for future development.

Quality scores reflect configured assessment rules rather than the factual accuracy of source data.

## License

This project is licensed under the Apache License 2.0.
See [LICENSE](LICENSE) for details.

## Project status

Version 0.1.0 — Functional research prototype.