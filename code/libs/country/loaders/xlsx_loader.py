"""Excel (xlsx) loader for country index files."""

from pathlib import Path
from typing import Any

import pandas as pd

from .base import BaseLoader, LoaderResult, excel_engine, make_row, norm_country, to_code_name


class XLSXLoader(BaseLoader):
    """Load Excel files and normalize to standard rows using source config."""

    @property
    def parser_name(self) -> str:
        return "xlsx"

    def load(self, path: Path, source_config: dict[str, Any]) -> LoaderResult:
        sheet = source_config.get("xlsx_sheet", 0)
        fmt = source_config.get("format", "long")
        engine = excel_engine(path)
        if fmt == "xlsx_transposed":
            df = pd.read_excel(path, sheet_name=sheet, engine=engine, header=None)
            return self._transposed_to_rows(df, source_config)
        df = pd.read_excel(path, sheet_name=sheet, engine=engine)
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
            code_suffix = metric_def.get("code", to_code_name(index_name))
            index_code = f"{code_prefix}_{code_suffix}" if code_prefix else code_suffix
            row_vals = df.iloc[row_idx]
            for col_idx, country_name in country_columns:
                if col_idx >= len(row_vals):
                    continue
                country = norm_country(country_name)
                if not country:
                    continue
                try:
                    val = row_vals.iloc[col_idx]
                    if pd.isna(val):
                        continue
                    val = float(val) if not isinstance(val, (int, float)) else float(val)
                except (TypeError, ValueError):
                    continue
                rows.append(make_row(country, None, index_name, index_code, val, default_year))
        return rows
