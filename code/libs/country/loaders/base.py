"""Base loader for country index files, and the row building shared by every format.

A loader reads one file into a DataFrame (`CSVLoader`, `XLSXLoader`) and turns
it into standardized rows with the methods here:

* long format: one row per country (and year) with one value column;
* wide format: one row per country, one column per index (``value_columns``
  and / or ``value_column_range``).
"""

import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import pandas as pd

# Type: list of dicts with keys country, country_code_original (optional), index_name, index_code, index_value, year
LoaderResult = list[dict[str, Any]]


def to_code_name(s: str) -> str:
    """Turn a human-readable name into a simplified code: lowercase, spaces/special -> underscore."""
    if s is None or (not isinstance(s, str) and pd.isna(s)) or not str(s).strip():
        return ""
    s = str(s).strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s\-/]+", "_", s)
    return s.strip("_")


def norm_country(val: Any) -> str:
    """Country cell as text ("" when missing)."""
    if pd.isna(val):
        return ""
    return str(val).strip()


def excel_engine(path: Path) -> str:
    """Use xlrd for .xls, openpyxl for .xlsx."""
    return "xlrd" if Path(path).suffix.lower() == ".xls" else "openpyxl"


def _normalize_col_for_match(s: str) -> str:
    """Normalize column name for matching: strip, replace curly/smart quotes, collapse spaces."""
    if not s or not isinstance(s, str):
        return ""
    # Remove BOM and zero-width characters that sometimes appear in Excel exports
    s = s.strip().replace("﻿", "").replace("​", "").replace("‌", "").replace("‍", "")
    s = s.strip()
    # Excel often uses Unicode curly quotes; normalize to ASCII straight quotes for matching
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    # Collapse multiple spaces to one so "Assertiveness  Societal Practices" still matches
    return re.sub(r"\s+", " ", s)


def find_column_match(want: str, columns: pd.Index) -> str | None:
    """The first column in ``columns`` matching ``want`` (exact, or after normalizing quotes and spaces)."""
    if want in columns:
        return want
    want_n = _normalize_col_for_match(want)
    for c in columns:
        if _normalize_col_for_match(str(c)) == want_n:
            return str(c)
    return None


def _year(value) -> int | None:
    """A year cell as int (None when missing or not a number)."""
    if pd.isna(value):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _code(row, code_col) -> str | None:
    """The country code given in the file, if any."""
    if not code_col:
        return None
    c = row[code_col]
    return str(c).strip() if pd.notna(c) and str(c).strip() else None


def make_row(country, code_orig, index_name, index_code, value, year) -> dict[str, Any]:
    """One standardized row."""
    return {"country": country, "country_code_original": code_orig, "index_name": index_name,
            "index_code": index_code, "index_value": value, "year": year}


class BaseLoader(ABC):
    """Abstract base for loading a single file into standardized rows."""

    @property
    @abstractmethod
    def parser_name(self) -> str:
        """Parser identifier (e.g. 'csv', 'xlsx')."""

    @abstractmethod
    def load(self, path: Path, source_config: dict[str, Any]) -> LoaderResult:
        """Load one file and return list of dicts with keys: country,
        country_code_original (optional), index_name, index_code, index_value, year."""

    @staticmethod
    def to_dataframe(rows: LoaderResult) -> pd.DataFrame:
        """Convert loader result to DataFrame (columns: country, country_code_original, index_name, index_code, index_value, year)."""
        if not rows:
            return pd.DataFrame()
        return pd.DataFrame(rows)

    @staticmethod
    def _index_code(cfg: dict[str, Any]) -> str:
        """Code of the single index of a long-format source."""
        prefix = (cfg.get("index_code_prefix") or "").strip()
        code_suffix = cfg.get("code", "")
        return (f"{prefix}_{code_suffix}" if prefix and code_suffix
                else to_code_name(cfg.get("index_name", "index")))

    def _long_to_rows(self, df: pd.DataFrame, cfg: dict[str, Any]) -> LoaderResult:
        """Long format: one value column (``columns.value``) per country and year."""
        cols = cfg["columns"]
        country_col, year_col = cols.get("country"), cols.get("year")
        value_col, code_col = cols.get("value"), cols.get("code")
        index_name = cfg.get("index_name", "index")
        index_code = self._index_code(cfg)
        if not value_col or value_col not in df.columns:
            return []
        if not country_col or country_col not in df.columns:
            return []
        code_col = code_col if code_col and code_col in df.columns else None
        year_col = year_col if year_col and year_col in df.columns else None
        if cfg.get("drop_if_code_empty") and code_col:
            df = df[df[code_col].notna() & (df[code_col].astype(str).str.strip() != "")]

        rows = []
        for _, r in df.iterrows():
            try:
                val = r[value_col]
                if pd.isna(val):
                    continue
                val = float(val) if not isinstance(val, (int, float)) else val
            except (TypeError, ValueError):
                continue
            rows.append(make_row(norm_country(r[country_col]), _code(r, code_col), index_name,
                                 index_code, val, _year(r[year_col]) if year_col else None))
        return rows

    def _wide_to_rows(self, df: pd.DataFrame, cfg: dict[str, Any]) -> LoaderResult:
        """Wide format: one column per index, from ``value_column_range``
        ([start, end), 0-based; end None = last column) and / or ``value_columns``
        (column names, or dicts with col, index_name / name and code). Columns
        are matched exactly or after normalizing quotes and spaces."""
        cols = cfg["columns"]
        country_col, code_col, year_col = cols.get("country"), cols.get("code"), cols.get("year")
        code_prefix = (cfg.get("index_code_prefix") or "").strip()
        default_year = cfg.get("year")

        # (column, index_name, code_suffix) per index
        metrics: list[tuple[str, str, str]] = []
        value_column_range = cfg.get("value_column_range")
        if value_column_range and len(value_column_range) >= 2:
            start = int(value_column_range[0])
            end = int(value_column_range[1]) if value_column_range[1] is not None else len(df.columns)
            for i in range(start, min(end, len(df.columns))):
                col_key = df.columns[i]
                if pd.isna(col_key) or str(col_key).strip() == "":
                    continue
                col_key = str(col_key).strip()
                metrics.append((col_key, col_key, to_code_name(col_key)))
        for vc in cfg.get("value_columns", []):
            if isinstance(vc, dict):
                col_key = vc.get("col")
                name = vc.get("index_name", vc.get("name", col_key or ""))
                if col_key:
                    metrics.append((col_key, name, vc.get("code", to_code_name(name))))
            else:
                metrics.append((str(vc), str(vc), to_code_name(str(vc))))

        if not country_col or country_col not in df.columns:
            return []
        existing = [(match, name, code) for col_key, name, code in metrics
                    if (match := find_column_match(col_key, df.columns)) is not None]
        if not existing:
            return []
        code_col = code_col if code_col and code_col in df.columns else None
        year_col = year_col if year_col and year_col in df.columns else None

        rows = []
        for _, r in df.iterrows():
            country = norm_country(r[country_col])
            code_orig = _code(r, code_col)
            year = default_year
            if year_col:
                y = _year(r[year_col])
                year = default_year if y is None else y
            for col_key, index_name, code_suffix in existing:
                val = r[col_key]
                if pd.isna(val):
                    continue
                try:
                    val = float(val)
                except (TypeError, ValueError):
                    continue
                index_code = f"{code_prefix}_{code_suffix}" if code_prefix else code_suffix
                rows.append(make_row(country, code_orig, index_name, index_code, val, year))
        return rows
