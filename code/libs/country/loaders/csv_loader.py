"""CSV loader for country index files (comma or semicolon, long or wide format)."""

from pathlib import Path
from typing import Any

import pandas as pd

from .base import BaseLoader, LoaderResult, _code, make_row, norm_country


class CSVLoader(BaseLoader):
    """Load CSV files and normalize to standard rows using source config."""

    @property
    def parser_name(self) -> str:
        return "csv"

    def load(self, path: Path, source_config: dict[str, Any]) -> LoaderResult:
        sep = source_config.get("csv_sep", ",")
        decimal_comma = source_config.get("value_decimal_comma", False)
        skiprows = source_config.get("csv_skiprows")
        df = pd.read_csv(path, sep=sep, encoding="utf-8", on_bad_lines="warn",
                         skiprows=skiprows or None)
        if decimal_comma and "value" in source_config.get("columns", {}):
            value_col = source_config["columns"]["value"]
            if value_col in df.columns:
                df[value_col] = df[value_col].astype(str).str.replace(",", ".", regex=False)
                df[value_col] = pd.to_numeric(df[value_col], errors="coerce")

        fmt = source_config.get("format", "long")
        if fmt == "long":
            return self._long_to_rows(df, source_config)
        if fmt == "wide_years":
            return self._wide_years_to_rows(df, source_config)
        return self._wide_to_rows(df, source_config)

    def _wide_years_to_rows(self, df: pd.DataFrame, cfg: dict[str, Any]) -> LoaderResult:
        """Wide format where columns are years and each row is a country with one metric."""
        cols = cfg["columns"]
        country_col = cols.get("country")
        code_col = cols.get("code")
        year_range = cfg.get("year_range")
        index_name = cfg.get("index_name", "index")
        index_code = self._index_code(cfg)

        if not country_col or country_col not in df.columns:
            return []

        year_cols: list[tuple[str, int]] = []
        for col in df.columns:
            try:
                y = int(str(col).strip())
                if year_range and (y < year_range[0] or y > year_range[1]):
                    continue
                year_cols.append((col, y))
            except (ValueError, TypeError):
                continue
        if not year_cols:
            return []

        # Drop year columns that are completely empty (no non-null, non-blank values)
        if cfg.get("drop_empty_year_columns", True):
            non_empty_year_cols: list[tuple[str, int]] = []
            for col_name, year in year_cols:
                s = df[col_name]
                empty = s.isna() | (s.astype(str).str.strip() == "")
                if (~empty).any():
                    non_empty_year_cols.append((col_name, year))
            year_cols = non_empty_year_cols

        code_col = code_col if code_col and code_col in df.columns else None
        rows = []
        for _, r in df.iterrows():
            country = norm_country(r[country_col])
            if not country:
                continue
            code_orig = _code(r, code_col)
            for col_name, year in year_cols:
                val = r[col_name]
                if pd.isna(val) or (isinstance(val, str) and val.strip() == ""):
                    continue
                try:
                    val = float(val)
                except (TypeError, ValueError):
                    continue
                rows.append(make_row(country, code_orig, index_name, index_code, val, year))
        return rows

