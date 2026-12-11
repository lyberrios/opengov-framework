from pathlib import Path
from typing import Any

import pandas as pd

from opengov.connectors.base import BaseConnector


class ExcelConnector(BaseConnector):
    """Extract records from Excel worksheets."""

    def __init__(
        self,
        file_path: str | Path,
        sheet_name: str | int = 0,
    ) -> None:
        self.file_path = Path(file_path)
        self.sheet_name = sheet_name

    def extract(self) -> list[dict[str, Any]]:
        """Read an Excel worksheet and return its records."""

        if not self.file_path.is_file():
            raise FileNotFoundError(f"Excel file not found: {self.file_path}")

        dataframe = pd.read_excel(
            self.file_path,
            sheet_name=self.sheet_name,
            engine="openpyxl",
            dtype=str,
            keep_default_na=False,
        )

        return dataframe.to_dict(orient="records")
