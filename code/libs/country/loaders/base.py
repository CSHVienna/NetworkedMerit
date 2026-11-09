"""Base loader interface for country index files."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import pandas as pd

# Type: list of dicts with keys country, country_code_original (optional), index_name, index_code, index_value, year
LoaderResult = list[dict[str, Any]]


class BaseLoader(ABC):
    """Abstract base for loading a single file into standardized rows."""

    @property
    @abstractmethod
    def parser_name(self) -> str:
        """Parser identifier (e.g. 'csv', 'xlsx')."""
        pass

    @abstractmethod
    def load(self, path: Path, source_config: dict[str, Any]) -> LoaderResult:
        """
        Load one file and return list of dicts with keys: country, country_code_original (optional), index_name, index_code, index_value, year.
        """
        pass

    @staticmethod
    def to_dataframe(rows: LoaderResult) -> pd.DataFrame:
        """Convert loader result to DataFrame (columns: country, country_code_original, index_name, index_code, index_value, year)."""
        if not rows:
            return pd.DataFrame()
        return pd.DataFrame(rows)
