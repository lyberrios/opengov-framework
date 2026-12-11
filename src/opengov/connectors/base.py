from abc import ABC, abstractmethod
from typing import Any


class BaseConnector(ABC):
    """Common interface for all public data connectors."""

    @abstractmethod
    def extract(self) -> list[dict[str, Any]]:
        """Extract raw records from the configured data source."""
        raise NotImplementedError
