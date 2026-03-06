"""Excel (xlsx) loader for country index files."""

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


class XLSXLoader(BaseLoader):
    """Load Excel files and normalize to standard rows using source config."""

    @property
    def parser_name(self) -> str:
        return "xlsx"

    def load(self, path: Path, source_config: dict[str, Any]) -> LoaderResult:
        sheet = source_config.get("xlsx_sheet", 0)
        fmt = source_config.get("format", "long")
        if fmt == "xlsx_transposed":
            df = pd.read_excel(path, sheet_name=sheet, engine="openpyxl", header=None)
            return self._transposed_to_rows(df, source_config)
        df = pd.read_excel(path, sheet_name=sheet, engine="openpyxl")
        if fmt == "long":
            return self._long_to_rows(df, source_config)
        return self._wide_to_rows(df, source_config)

    def _transposed_to_rows(self, df: pd.DataFrame, cfg: dict[str, Any]) -> LoaderResult:
        """Layout: countries as columns; header_row = country names. xlsx_metrics = list of {row, name, code}."""
        header_row = cfg.get("xlsx_header_row", 0)
        metric_col = cfg.get("xlsx_metric_column", 0)
        xlsx_metrics = cfg.get("xlsx_metrics")
        code_prefix = (cfg.get("index_code_prefix") or "").strip()
        default_year = cfg.get("year")

        if not xlsx_metrics or len(xlsx_metrics) == 0:
            return []

        row_indices = [m["row"] for m in xlsx_metrics]
        if df.shape[0] <= max(row_indices):
            return []

        # Header: country names (column index -> country name)
        raw_header = df.iloc[header_row].astype(str).str.strip()
        country_columns = [
            (i, c) for i, c in enumerate(raw_header)
            if i != metric_col and c and c != "nan" and not c.startswith("_")
        ]
        if not country_columns:
            return []

        rows = []
        for metric_def, row_idx in zip(xlsx_metrics, row_indices):
            index_name = metric_def.get("index_name", metric_def.get("name", ""))
            code_suffix = metric_def.get("code", _to_code_name(index_name))
            index_code = f"{code_prefix}_{code_suffix}" if code_prefix else code_suffix
            row_vals = df.iloc[row_idx]
            for col_idx, country_name in country_columns:
                if col_idx >= len(row_vals):
                    continue
                country = _norm_country(country_name)
                if not country:
                    continue
                try:
                    val = row_vals.iloc[col_idx]
                    if pd.isna(val):
                        continue
                    val = float(val) if not isinstance(val, (int, float)) else float(val)
                except (TypeError, ValueError):
                    continue
                rows.append({
                    "country": country,
                    "country_code_original": None,
                    "index_name": index_name,
                    "index_code": index_code,
                    "index_value": val,
                    "year": default_year,
                })
        return rows

    def _long_to_rows(self, df: pd.DataFrame, cfg: dict[str, Any]) -> LoaderResult:
        cols = cfg["columns"]
        country_col = cols.get("country")
        code_col = cols.get("code")
        year_col = cols.get("year")
        value_col = cols.get("value")
        index_name = cfg.get("index_name", "index")
        prefix = (cfg.get("index_code_prefix") or "").strip()
        code_suffix = cfg.get("code", "")
        index_code = f"{prefix}_{code_suffix}" if prefix and code_suffix else _to_code_name(index_name)

        if not value_col or value_col not in df.columns:
            return []
        if not country_col or country_col not in df.columns:
            return []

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
        year_col = cols.get("year")
        value_columns = cfg.get("value_columns", [])
        code_prefix = (cfg.get("index_code_prefix") or "").strip()
        default_year = cfg.get("year")

        # Normalize to list of (col_key, index_name, code_suffix); support dicts or legacy strings
        metrics: list[tuple[str, str, str]] = []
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

        rows = []
        for _, r in df.iterrows():
            country = _norm_country(r[country_col])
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
                    "country_code_original": None,
                    "index_name": index_name,
                    "index_code": index_code,
                    "index_value": val,
                    "year": year,
                })
        return rows


def _norm_country(val: Any) -> str:
    if pd.isna(val):
        return ""
    return str(val).strip() or ""
