"""CSV loader for country index files (comma or semicolon, long or wide format)."""

import re
from pathlib import Path
from typing import Any

import pandas as pd

from .base import BaseLoader, LoaderResult


def _to_code_name(s: str) -> str:
    """Turn a human-readable name into a simplified code: lowercase, spaces/special -> underscore."""
    if not s:
        return ""
    s = str(s).strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s\-/]+", "_", s)
    return s.strip("_")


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

    def _long_to_rows(self, df: pd.DataFrame, cfg: dict[str, Any]) -> LoaderResult:
        cols = cfg["columns"]
        country_col = cols.get("country")
        year_col = cols.get("year")
        value_col = cols.get("value")
        code_col = cols.get("code")
        index_name = cfg.get("index_name", "index")
        prefix = (cfg.get("index_code_prefix") or "").strip()
        code_suffix = cfg.get("code", "")
        index_code = f"{prefix}_{code_suffix}" if prefix and code_suffix else _to_code_name(index_name)

        if not value_col or value_col not in df.columns:
            return []
        if not country_col or country_col not in df.columns:
            return []

        df = df.copy()
        if cfg.get("drop_if_code_empty") and code_col and code_col in df.columns:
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
            country = _norm_country(r[country_col])
            code_orig = None
            if code_col and code_col in df.columns:
                c = r[code_col]
                if pd.notna(c) and str(c).strip():
                    code_orig = str(c).strip()
            year = None
            if year_col and year_col in df.columns:
                y = r[year_col]
                if pd.notna(y):
                    try:
                        year = int(float(y))
                    except (TypeError, ValueError):
                        pass
            rows.append({
                "country": country,
                "country_code_original": code_orig,
                "index_name": index_name,
                "index_code": index_code,
                "index_value": val,
                "year": year,
            })
        return rows

    def _wide_to_rows(self, df: pd.DataFrame, cfg: dict[str, Any]) -> LoaderResult:
        cols = cfg["columns"]
        country_col = cols.get("country")
        code_col = cols.get("code")
        year_col = cols.get("year")
        value_columns = cfg.get("value_columns", [])
        value_column_range = cfg.get("value_column_range")
        code_prefix = (cfg.get("index_code_prefix") or "").strip()
        default_year = cfg.get("year")

        metrics: list[tuple[str, str, str]] = []
        if value_column_range and len(value_column_range) >= 2:
            start = int(value_column_range[0])
            end = int(value_column_range[1]) if value_column_range[1] is not None else len(df.columns)
            for i in range(start, min(end, len(df.columns))):
                col_key = df.columns[i]
                if pd.isna(col_key) or str(col_key).strip() == "":
                    continue
                col_key = str(col_key).strip()
                metrics.append((col_key, col_key, _to_code_name(col_key)))
        for vc in value_columns:
            if isinstance(vc, dict):
                col_key = vc.get("col")
                name = vc.get("index_name", vc.get("name", col_key or ""))
                code = vc.get("code", _to_code_name(name))
                if col_key:
                    metrics.append((col_key, name, code))
            else:
                col_key = str(vc)
                metrics.append((col_key, col_key, _to_code_name(col_key)))

        if not country_col or country_col not in df.columns:
            return []
        existing = [(col_key, name, code) for col_key, name, code in metrics if col_key in df.columns]
        if not existing:
            return []
        use_year_col = year_col and year_col in df.columns
        use_code_col = code_col and code_col in df.columns

        rows = []
        for _, r in df.iterrows():
            country = _norm_country(r[country_col])
            code_orig = None
            if use_code_col:
                c = r[code_col]
                if pd.notna(c) and str(c).strip():
                    code_orig = str(c).strip()
            year = default_year
            if use_year_col:
                y = r[year_col]
                if pd.notna(y):
                    try:
                        year = int(float(y))
                    except (TypeError, ValueError):
                        pass
            for col_key, index_name, code_suffix in existing:
                val = r[col_key]
                if pd.isna(val):
                    continue
                try:
                    val = float(val) if not isinstance(val, (int, float)) else float(val)
                except (TypeError, ValueError):
                    continue
                index_code = f"{code_prefix}_{code_suffix}" if code_prefix else code_suffix
                rows.append({
                    "country": country,
                    "country_code_original": code_orig,
                    "index_name": index_name,
                    "index_code": index_code,
                    "index_value": val,
                    "year": year,
                })
        return rows

    def _wide_years_to_rows(self, df: pd.DataFrame, cfg: dict[str, Any]) -> LoaderResult:
        """Wide format where columns are years and each row is a country with one metric."""
        cols = cfg["columns"]
        country_col = cols.get("country")
        code_col = cols.get("code")
        year_range = cfg.get("year_range")
        index_name = cfg.get("index_name", "index")
        prefix = (cfg.get("index_code_prefix") or "").strip()
        code_suffix = cfg.get("code", "")
        index_code = f"{prefix}_{code_suffix}" if prefix and code_suffix else _to_code_name(index_name)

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

        use_code_col = code_col and code_col in df.columns
        rows = []
        for _, r in df.iterrows():
            country = _norm_country(r[country_col])
            if not country:
                continue
            code_orig = None
            if use_code_col:
                c = r[code_col]
                if pd.notna(c) and str(c).strip():
                    code_orig = str(c).strip()
            for col_name, year in year_cols:
                val = r[col_name]
                if pd.isna(val) or (isinstance(val, str) and val.strip() == ""):
                    continue
                try:
                    val = float(val)
                except (TypeError, ValueError):
                    continue
                rows.append({
                    "country": country,
                    "country_code_original": code_orig,
                    "index_name": index_name,
                    "index_code": index_code,
                    "index_value": val,
                    "year": year,
                })
        return rows


def _norm_country(val: Any) -> str:
    if pd.isna(val):
        return ""
    s = str(val).strip()
    return s if s else ""
