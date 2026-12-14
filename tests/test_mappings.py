import pytest
import yaml
from pydantic import ValidationError

from opengov.transformers.mapping_loader import load_mapping


@pytest.fixture
def mapping_data():
    """Create a reusable mapping configuration."""

    return {
        "source": {
            "source_id": "test-source",
            "source_name": "Test Budget",
            "organization": "Test Municipality",
            "original_format": "csv",
        },
        "domain": "budget",
        "common_fields": {
            "title": "ProjectName",
        },
        "payload_fields": {
            "fiscal_year": "Year",
            "category": "Department",
            "amount_allocated": "Allocated",
            "currency": "Currency",
        },
    }


def write_mapping(tmp_path, data):
    """Write a temporary YAML configuration."""

    path = tmp_path / "mapping.yaml"

    path.write_text(
        yaml.safe_dump(data),
        encoding="utf-8",
    )

    return path


def test_valid_mapping(tmp_path, mapping_data):
    """Load a valid mapping configuration."""

    path = write_mapping(tmp_path, mapping_data)
    config = load_mapping(path)

    assert config.domain == "budget"
    assert config.source.original_format == "csv"
    assert config.payload_fields["fiscal_year"] == "Year"


def test_missing_mapping_file(tmp_path):
    """Reject missing configuration files."""

    with pytest.raises(FileNotFoundError):
        load_mapping(tmp_path / "missing.yaml")


def test_unsupported_mapping_domain(tmp_path, mapping_data):
    """Reject unregistered domains."""

    mapping_data["domain"] = "unknown"

    path = write_mapping(tmp_path, mapping_data)

    with pytest.raises(ValueError, match="Unsupported domain"):
        load_mapping(path)


def test_missing_source_metadata(tmp_path, mapping_data):
    """Reject incomplete source metadata."""

    del mapping_data["source"]["organization"]

    path = write_mapping(tmp_path, mapping_data)

    with pytest.raises(ValidationError):
        load_mapping(path)


def test_invalid_mapping_format(tmp_path, mapping_data):
    """Reject unsupported source formats."""

    mapping_data["source"]["original_format"] = "unknown"

    path = write_mapping(tmp_path, mapping_data)

    with pytest.raises(ValidationError):
        load_mapping(path)


def test_invalid_yaml_syntax(tmp_path):
    """Reject malformed YAML configurations."""

    path = tmp_path / "invalid.yaml"

    path.write_text(
        "source: [invalid",
        encoding="utf-8",
    )

    with pytest.raises(yaml.YAMLError):
        load_mapping(path)
