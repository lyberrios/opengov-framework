import sqlite3
from contextlib import closing

import pandas as pd
import pytest

from opengov.connectors.base import BaseConnector
from opengov.connectors.csv_connector import CSVConnector
from opengov.connectors.excel_connector import ExcelConnector
from opengov.connectors.sqlite_connector import SQLiteConnector


def test_base_connector_is_abstract():
    """The abstract connector cannot be instantiated."""

    with pytest.raises(TypeError):
        BaseConnector()


def test_csv_connector(tmp_path):
    """Extract records from a CSV file."""

    file_path = tmp_path / "budget.csv"

    file_path.write_text(
        "year,category,amount\n2025,Education,500000\n",
        encoding="utf-8",
    )

    connector = CSVConnector(file_path)
    records = connector.extract()

    assert len(records) == 1
    assert records[0]["category"] == "Education"
    assert records[0]["amount"] == "500000"


def test_csv_custom_delimiter(tmp_path):
    """Support CSV files with alternative delimiters."""

    file_path = tmp_path / "budget.csv"

    file_path.write_text(
        "year;category;amount\n2025;Health;300000\n",
        encoding="utf-8",
    )

    connector = CSVConnector(file_path, delimiter=";")
    records = connector.extract()

    assert records[0]["category"] == "Health"


def test_csv_missing_file(tmp_path):
    """Reject missing CSV files."""

    connector = CSVConnector(tmp_path / "missing.csv")

    with pytest.raises(FileNotFoundError):
        connector.extract()


def test_excel_connector(tmp_path):
    """Extract records from an Excel worksheet."""

    file_path = tmp_path / "budget.xlsx"

    dataframe = pd.DataFrame(
        {
            "year": [2025],
            "category": ["Education"],
            "amount": [500000],
        }
    )

    dataframe.to_excel(
        file_path,
        sheet_name="Budget",
        index=False,
    )

    connector = ExcelConnector(
        file_path,
        sheet_name="Budget",
    )

    records = connector.extract()

    assert len(records) == 1
    assert records[0]["category"] == "Education"
    assert records[0]["amount"] == "500000"


def test_excel_missing_file(tmp_path):
    """Reject missing Excel files."""

    connector = ExcelConnector(tmp_path / "missing.xlsx")

    with pytest.raises(FileNotFoundError):
        connector.extract()


def test_sqlite_connector(tmp_path):
    """Extract records from a SQLite database."""

    database_path = tmp_path / "budget.db"

    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute(
            """
            CREATE TABLE budgets (
                year INTEGER,
                category TEXT,
                amount INTEGER
            )
            """
        )

        connection.execute(
            "INSERT INTO budgets VALUES (?, ?, ?)",
            (2025, "Education", 500000),
        )

        connection.commit()

    connector = SQLiteConnector(
        database_path,
        query="SELECT * FROM budgets",
    )

    records = connector.extract()

    assert len(records) == 1
    assert records[0]["category"] == "Education"
    assert records[0]["amount"] == 500000


def test_sqlite_missing_file(tmp_path):
    """Reject missing SQLite databases."""

    connector = SQLiteConnector(
        tmp_path / "missing.db",
        query="SELECT * FROM budgets",
    )

    with pytest.raises(FileNotFoundError):
        connector.extract()


def test_sqlite_read_only(tmp_path):
    """Prevent modifications to the source database."""

    database_path = tmp_path / "budget.db"

    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("CREATE TABLE budgets (amount INTEGER)")
        connection.commit()

    connector = SQLiteConnector(
        database_path,
        query="DELETE FROM budgets",
    )

    with pytest.raises(sqlite3.OperationalError):
        connector.extract()
