from pathlib import Path
from typing import Any

import pandas as pd

from opengov.connectors.base import BaseConnector


class CSVConnector(BaseConnector):
    """Extract records from CSV files."""

    def __init__(
        self,
        file_path: str | Path,
        delimiter: str = ",",
        encoding: str = "utf-8-sig",
    ) -> None:
        self.file_path = Path(file_path)
        self.delimiter = delimiter
        self.encoding = encoding

    def extract(self) -> list[dict[str, Any]]:
        """Read a CSV file and return its records."""

        if not self.file_path.is_file():
            raise FileNotFoundError(f"CSV file not found: {self.file_path}")

        # Preserve source values as text until normalization.
        dataframe = pd.read_csv(
            self.file_path,
            sep=self.delimiter,
            encoding=self.encoding,
            dtype=str,
            keep_default_na=False,
        )

        return dataframe.to_dict(orient="records")
