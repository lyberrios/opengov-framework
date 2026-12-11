import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from opengov.connectors.base import BaseConnector


class SQLiteConnector(BaseConnector):
    """Extract records from SQLite databases."""

    def __init__(
        self,
        database_path: str | Path,
        query: str,
    ) -> None:
        self.database_path = Path(database_path)
        self.query = query

    def extract(self) -> list[dict[str, Any]]:
        """Execute a query and return the resulting records."""

        if not self.database_path.is_file():
            raise FileNotFoundError(f"Database not found: {self.database_path}")

        # Open the source database in read-only mode.
        database_uri = self.database_path.resolve().as_uri() + "?mode=ro"

        with closing(sqlite3.connect(database_uri, uri=True)) as connection:
            connection.row_factory = sqlite3.Row

            cursor = connection.execute(self.query)

            return [dict(row) for row in cursor.fetchall()]
