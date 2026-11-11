"""
CountryIndices API: load and standardize country indices from configured sources.

Logic:
1. Full load: read all source files once, normalize (country_name, country_code, country_id, is_country), dedupe.
2. Mode only filters/aggregates that full table (latest_available, latest_year, latest_full_year_per_country, or all_years).
3. Optional cache_file: if it exists, load from it (no source files read); if not, build full table, save to cache_file, then apply mode.
"""

from pathlib import Path
from typing import Literal

import pandas as pd

import re
import textwrap

from .config import get_base_path, get_country_indices
from .loaders import CSVLoader, XLSXLoader
from .loaders.base import BaseLoader, LoaderResult
from .normalize import GLOBE_COUNTRY_MERGE, is_valid_iso_country_code, resolve, short_name
from .schema import MODE_ALL_YEARS, MODE_LATEST_AVAILABLE, MODE_LATEST_FULL_YEAR_PER_COUNTRY, MODE_LATEST_YEAR, STANDARD_COLUMNS


def _to_code_name(s: str) -> str:
    """Turn a human-readable name into a simplified code (for backfilling index_code)."""
    if pd.isna(s) or not str(s).strip():
        return ""
    s = str(s).strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s\-/]+", "_", s)
    return s.strip("_")


def _warn_name_collisions(df: pd.DataFrame, key: list[str]) -> None:
    """
    Print the rows that drop_duplicates(key) will collapse although they come from
    different source names. Only the first row is kept, so two names landing on one
    country usually means a wrong match (e.g. "Niger" resolved to Nigeria, which
    replaced Nigeria's own values). Exact repeats of one name are harmless and ignored.
    """
    dup = df[df.duplicated(key, keep=False)]
    if dup.empty:
        return
    names = dup.groupby(key, dropna=False)["country_original"].agg(lambda s: tuple(dict.fromkeys(s)))
    names = names[names.map(len) > 1].rename("names").reset_index()
    if names.empty:
        return
    print(f"WARNING: different source names resolve to the same country for {len(names)} "
          "(country, index, year) keys; only the first name's value is kept:")
    for (cid, clash), grp in names.groupby(["country_id", "names"], sort=True):
        example = grp.iloc[0]
        print(f"  {cid} <- {', '.join(map(repr, clash))}  ({len(grp)} index-years, "
              f"e.g. {example['index_code']} {example['year']})")


def _report_unmatched(df: pd.DataFrame) -> None:
    """
    Print the source names that did not resolve to an ISO country (is_country False).
    Expected: aggregates and historical entities ("World", "Sub-Saharan Africa (WB)",
    "Baden"). A real country in this list is a spelling resolve() does not know:
    add it to COUNTRY_ALIASES in normalize.py.
    """
    names = sorted(df.loc[~df["is_country"], "country_original"].unique(), key=str.lower)
    if not names:
        return
    print(f"Not matched to a country ({len(names)} names; excluded from country views):")
    print(textwrap.fill(", ".join(names), width=100, initial_indent="  ", subsequent_indent="  "))


def _add_short_names(df: pd.DataFrame) -> pd.DataFrame:
    """Add ``country_short`` (display name, e.g. "South Korea") from country_code;
    non-countries keep their country_name."""
    codes = df["country_code"].dropna().unique()
    short = {c: short_name(c) for c in codes}
    df["country_short"] = df["country_code"].map(short).fillna(df["country_name"])
    return df


def _merge_globe_countries(rows: LoaderResult) -> LoaderResult:
    """
    Merge GLOBE split countries into one row per (country, index_code, year) by averaging index_value.
    Uses GLOBE_COUNTRY_MERGE to map raw names (e.g. "South Africa (Black Sample)") to merged name ("South Africa").
    """
    if not rows:
        return rows
    for r in rows:
        raw = (r.get("country") or "").strip()
        r["country"] = GLOBE_COUNTRY_MERGE.get(raw, raw)
    df = pd.DataFrame(rows)
    agg = df.groupby(["country", "index_code", "year"], as_index=False).agg(
        index_value=("index_value", "mean"),
        index_name=("index_name", "first"),
        country_code_original=("country_code_original", "first"),
    )
    return agg.to_dict("records")


class CountryIndices:
    """
    Load and standardize country indices from configured sources.

    Usage:
        ci = CountryIndices()
        # No cache: build from sources each time
        df = ci.load(mode="latest_available")
        df = ci.load(mode="latest_year")
        df = ci.load(mode="latest_full_year_per_country", k=5)
        df = ci.load(mode="all_years")

        # With cache: use file if it exists, else build once and save
        df = ci.load(mode="latest_available", cache_file="results/post/country_indices/country_indices.parquet")
        df = ci.load(mode="latest_year", cache_file="results/post/country_indices/country_indices.parquet")
        df = ci.load(mode="latest_full_year_per_country", cache_file="...", k=5)
        df = ci.load(mode="all_years", cache_file="results/post/country_indices/country_indices.parquet")

        # Access year selection log after latest_full_year_per_country:
        ci.year_selection_log  # DataFrame: index_code, index_name, selected_year, country_count
    """

    def __init__(self, base_path: Path | None = None):
        self._base_path = base_path or get_base_path()
        self._loaders: dict[str, BaseLoader] = {
            "csv": CSVLoader(),
            "xlsx": XLSXLoader(),
        }

    def load(
        self,
        mode: Literal["all_years", "latest_available", "latest_year", "latest_full_year_per_country"] = "latest_available",
        cache_file: str | Path | None = None,
        base_path: Path | None = None,
        sources: list[dict] | None = None,
        k: int = 5,
    ) -> pd.DataFrame:
        """
        Load country indices and return a DataFrame filtered by mode.

        Steps:
        1. Get full standardized table: from cache_file if it exists, else build from all source files and save to cache_file (if given).
        2. Apply mode (filter/aggregate) and return.

        Parameters
        ----------
        mode : 'latest_available' | 'latest_year' | 'all_years' | 'latest_full_year_per_country'
            - latest_available: one row per (country_id, index_code) with the latest
              available value per country; years may differ across countries.
            - latest_year: one row per (country_id, index_code) using only the single
              latest year that has data for each index (same year for all countries
              within an index; countries without data for that year are dropped).
            - all_years: only indices that have multiple years; full timeseries.
            - latest_full_year_per_country: per index, among the k most recent years
              pick the year with the most country coverage. Selection metadata is
              stored in ``self.year_selection_log`` (DataFrame with columns
              index_code, index_name, selected_year, country_count).
        cache_file : optional path to a cache file (.parquet or .csv). If it exists, the full table is loaded from it (no source files read). If it does not exist, the full table is built, saved here, then mode is applied.
        base_path : optional path to data root (only used when building from sources).
        sources : optional list of source config dicts (only used when building from sources).
        k : number of most-recent years to consider per index (only used by latest_full_year_per_country). Default 5.

        Returns
        -------
        DataFrame with standard columns. country_code is ISO 3166-1 alpha-3. is_country is True for countries, False for aggregates/regions (e.g. World, Bavaria).
        """
        path = Path(cache_file) if cache_file else None
        if path is not None and path.exists():
            full_df = self._read_cache(path)
            # Correct is_country for cached data (may have been built with old logic)
            if "country_code" in full_df.columns and "is_country" in full_df.columns:
                full_df["is_country"] = full_df["country_code"].apply(
                    lambda x: x is not None and pd.notna(x) and is_valid_iso_country_code(str(x))
                )
        else:
            full_df = self._build_full_df(
                base_path=base_path or self._base_path,
                sources=sources or get_country_indices(),
            )
            if path is not None and not full_df.empty:
                self._write_cache(full_df, path)

        if full_df.empty:
            return pd.DataFrame(columns=list(STANDARD_COLUMNS))

        if mode == MODE_LATEST_AVAILABLE:
            return self._apply_latest_available(full_df)
        if mode == MODE_LATEST_YEAR:
            return self._apply_latest_year(full_df)
        if mode == MODE_ALL_YEARS:
            return self._apply_all_years(full_df)
        if mode == MODE_LATEST_FULL_YEAR_PER_COUNTRY:
            return self._apply_latest_full_year_per_country(full_df, k=k)
        return full_df[list(STANDARD_COLUMNS)].copy()

    def _build_full_df(self, base_path: Path, sources: list[dict]) -> pd.DataFrame:
        """Load all source files, normalize (names, code, id, is_country), dedupe. No mode applied."""
        all_rows: LoaderResult = []
        for src in sources:
            parser = src.get("parser", "csv")
            loader = self._loaders.get(parser)
            if not loader:
                continue
            pattern = src.get("path", "")
            if not pattern:
                continue
            full_pattern = base_path / pattern
            files = sorted(full_pattern.parent.glob(full_pattern.name))
            for filepath in files:
                if not filepath.is_file():
                    continue
                try:
                    rows = loader.load(filepath, src)
                    if "GLOBE" in pattern:
                        rows = _merge_globe_countries(rows)
                    all_rows.extend(rows)
                except Exception as e:
                    print(f"Error loading {filepath}: {e}")
                    continue

        df = pd.DataFrame(all_rows)
        if df.empty or "country" not in df.columns:
            return pd.DataFrame(columns=list(STANDARD_COLUMNS))

        df = df[df["country"].notna() & (df["country"].astype(str).str.strip() != "")].copy()
        df["country_original"] = df["country"].astype(str).str.strip()
        if "country_code_original" not in df.columns:
            df["country_code_original"] = None

        resolved = df.apply(
            lambda r: resolve(
                r["country_original"],
                r["country_code_original"] if pd.notna(r["country_code_original"]) and str(r["country_code_original"]).strip() else None,
            ),
            axis=1,
        )
        df["country_name"] = [r.country_name for r in resolved]
        df["country_code"] = [r.country_code for r in resolved]
        df["country_id"] = [r.country_id for r in resolved]
        df["is_country"] = df["country_code"].apply(
            lambda x: x is not None and pd.notna(x) and is_valid_iso_country_code(str(x))
        )
        df = _add_short_names(df)
        df = df.drop(columns=["country"], errors="ignore")
        if "index_code" not in df.columns or df["index_code"].isna().all():
            df["index_code"] = df["index_name"].astype(str).map(_to_code_name)
        df = df[list(STANDARD_COLUMNS)]
        key = ["country_id", "index_code", "year"]
        _report_unmatched(df)
        _warn_name_collisions(df, key)
        df = df.drop_duplicates(subset=key, keep="first")
        return df

    def _read_cache(self, path: Path) -> pd.DataFrame:
        """Load full standardized DataFrame from cache file (.parquet or .csv)."""
        suffix = path.suffix.lower()
        if suffix == ".csv":
            df = pd.read_csv(path)
            for c in STANDARD_COLUMNS:
                if c not in df.columns:
                    df[c] = None
            df = df[list(STANDARD_COLUMNS)] if all(c in df.columns for c in STANDARD_COLUMNS) else pd.DataFrame(columns=list(STANDARD_COLUMNS))
        else:
            df = pd.read_parquet(path)
        if not df.empty and "country_short" not in df.columns:  # cache built before country_short
            df = _add_short_names(df)
        if not df.empty and ("index_code" not in df.columns or df["index_code"].isna().all()):
            df["index_code"] = df["index_name"].astype(str).map(_to_code_name)
        return df

    def _write_cache(self, df: pd.DataFrame, path: Path) -> None:
        """Save full standardized DataFrame to cache file (.parquet or .csv)."""
        path.parent.mkdir(parents=True, exist_ok=True)
        suffix = path.suffix.lower()
        if suffix == ".csv":
            df.to_csv(path, index=False)
        else:
            df.to_parquet(path, index=False)

    def _apply_latest_available(self, df: pd.DataFrame) -> pd.DataFrame:
        """One row per (country_id, index_code): each country's latest available year (years may differ across countries)."""
        df = df.copy()
        if "index_code" not in df.columns or df["index_code"].isna().all():
            df["index_code"] = df["index_name"].astype(str).map(_to_code_name)
        df["year"] = pd.to_numeric(df["year"], errors="coerce")
        has_year = df["year"].notna()
        no_year = df[~has_year].drop_duplicates(subset=["country_id", "index_code"], keep="first")
        with_year = df[has_year]
        if with_year.empty:
            self.year_selection_log = pd.DataFrame(
                columns=["index_code", "index_name", "min_year", "max_year", "country_count"]
            )
            return no_year[list(STANDARD_COLUMNS)].reset_index(drop=True)
        latest = with_year.loc[with_year.groupby(["country_id", "index_code"])["year"].idxmax()]

        selection_records: list[dict] = []
        for code, grp in latest.groupby("index_code"):
            years_used = grp["year"].dropna()
            selection_records.append({
                "index_code": code,
                "index_name": grp["index_name"].iloc[0],
                "min_year": int(years_used.min()),
                "max_year": int(years_used.max()),
                "country_count": int(len(grp)),
            })
        self.year_selection_log = pd.DataFrame(selection_records).sort_values(
            "index_code"
        ).reset_index(drop=True)

        out = pd.concat([no_year, latest], ignore_index=True)
        out = out[list(STANDARD_COLUMNS)]
        return out.sort_values(["country_name", "index_code"]).reset_index(drop=True)

    def _apply_latest_year(self, df: pd.DataFrame) -> pd.DataFrame:
        """One row per (country_id, index_code): only the single latest year per index (same year for all countries within each index)."""
        df = df.copy()
        if "index_code" not in df.columns or df["index_code"].isna().all():
            df["index_code"] = df["index_name"].astype(str).map(_to_code_name)
        df["year"] = pd.to_numeric(df["year"], errors="coerce")
        has_year = df[df["year"].notna()]
        no_year = df[df["year"].isna()].drop_duplicates(subset=["country_id", "index_code"], keep="first")
        if has_year.empty:
            self.year_selection_log = pd.DataFrame(
                columns=["index_code", "index_name", "selected_year", "country_count"]
            )
            return no_year[list(STANDARD_COLUMNS)].reset_index(drop=True)
        max_year_per_index = has_year.groupby("index_code")["year"].max()
        merged = has_year.merge(
            max_year_per_index.rename("_max_year"),
            left_on="index_code",
            right_index=True,
        )
        latest = merged[merged["year"] == merged["_max_year"]].drop(columns=["_max_year"])
        latest = latest.drop_duplicates(subset=["country_id", "index_code"], keep="first")

        selection_records: list[dict] = []
        for code, yr in max_year_per_index.items():
            grp = latest[latest["index_code"] == code]
            selection_records.append({
                "index_code": code,
                "index_name": grp["index_name"].iloc[0] if not grp.empty else "",
                "selected_year": int(yr),
                "country_count": int(len(grp)),
            })
        self.year_selection_log = pd.DataFrame(selection_records).sort_values(
            "index_code"
        ).reset_index(drop=True)

        out = pd.concat([no_year, latest], ignore_index=True)
        out = out[list(STANDARD_COLUMNS)]
        return out.sort_values(["country_name", "index_code"]).reset_index(drop=True)

    def _apply_all_years(self, df: pd.DataFrame) -> pd.DataFrame:
        """Filter full table: only indices with multiple years; keep full timeseries."""
        df = df.copy()
        if "index_code" not in df.columns or df["index_code"].isna().all():
            df["index_code"] = df["index_name"].astype(str).map(_to_code_name)
        df["year"] = pd.to_numeric(df["year"], errors="coerce")
        df = df[df["year"].notna()]
        if df.empty:
            return pd.DataFrame(columns=list(STANDARD_COLUMNS))
        year_counts = df.groupby("index_code")["year"].nunique()
        multi_year_codes = year_counts[year_counts > 1].index.tolist()
        out = df[df["index_code"].isin(multi_year_codes)][list(STANDARD_COLUMNS)]
        return out.sort_values(["index_code", "country_name", "year"]).reset_index(drop=True)

    def _apply_latest_full_year_per_country(self, df: pd.DataFrame, k: int = 5) -> pd.DataFrame:
        """Per index, among the *k* most recent years pick the year with the highest country coverage.

        For each index_code:
        1. Rank available years descending and keep the top *k*.
        2. Count how many distinct country_id values have a non-null index_value in each of those years.
        3. Select the year with the highest count (ties broken by most recent year).
        4. Return only rows for the selected year.

        A selection log is stored in ``self.year_selection_log`` – a DataFrame
        with columns (index_code, index_name, selected_year, country_count).
        """
        df = df.copy()
        if "index_code" not in df.columns or df["index_code"].isna().all():
            df["index_code"] = df["index_name"].astype(str).map(_to_code_name)
        df["year"] = pd.to_numeric(df["year"], errors="coerce")

        valid = df[df["year"].notna() & df["index_value"].notna()].copy()

        if valid.empty:
            self.year_selection_log = pd.DataFrame(
                columns=["index_code", "index_name", "selected_year", "country_count"]
            )
            return pd.DataFrame(columns=list(STANDARD_COLUMNS))

        selection_records: list[dict] = []
        keep_frames: list[pd.DataFrame] = []

        for code, grp in valid.groupby("index_code"):
            top_k_years = grp["year"].drop_duplicates().nlargest(k).values
            candidates = grp[grp["year"].isin(top_k_years)]
            coverage = (
                candidates.groupby("year")["country_id"]
                .nunique()
                .reset_index()
                .rename(columns={"country_id": "country_count"})
            )
            best = coverage.sort_values(
                ["country_count", "year"], ascending=[False, False]
            ).iloc[0]


            selection_records.append({
                "index_code": code,
                "index_name": grp["index_name"].iloc[0],
                "selected_year": int(best["year"]),
                "country_count": int(best["country_count"]),
            })
            keep_frames.append(grp[grp["year"] == best["year"]])

        self.year_selection_log = pd.DataFrame(selection_records).sort_values(
            "index_code"
        ).reset_index(drop=True)

        out = pd.concat(keep_frames, ignore_index=True) if keep_frames else pd.DataFrame(columns=list(STANDARD_COLUMNS))
        out = out.drop_duplicates(subset=["country_id", "index_code"], keep="first")
        return out[list(STANDARD_COLUMNS)].sort_values(["country_name", "index_code"]).reset_index(drop=True)
