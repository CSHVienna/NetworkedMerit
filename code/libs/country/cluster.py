"""
Cluster countries by similarity on a given index (metric).

Supports:
- latest_only: one value per country → cluster on that single value (or optionally
  load all_years and take latest yourself before clustering).
- all_years with strategy:
  - "vector": each country = vector of metric values (one per year); one global clustering.
  - "per_year": group by year, cluster countries within each year separately.
"""

from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from .schema import STANDARD_COLUMNS


def _ensure_df(data: str | Path | pd.DataFrame) -> pd.DataFrame:
    if isinstance(data, pd.DataFrame):
        return data
    path = Path(data)
    if not path.suffix.lower() == ".parquet":
        raise ValueError("File must be a .parquet path or a DataFrame.")
    return pd.read_parquet(path)


def _filter_metric(
    df: pd.DataFrame,
    metric: str,
    countries_only: bool = True,
) -> pd.DataFrame:
    out = df[df["index_code"] == metric].copy()
    if out.empty:
        raise ValueError(f"Metric {metric!r} not found. Available: {sorted(df['index_code'].unique())}")
    if countries_only and "is_country" in out.columns:
        out = out[out["is_country"] == True]
    return out


class CountryClusterer:
    """
    Cluster countries by a given index (metric).

    For data with a single value per country (e.g. latest_only), clustering is
    done on that value (optionally with other metrics as extra features).

    For all_years data you can choose:
    - all_years_strategy="vector": each country is a vector (one value per year);
      one clustering over all countries based on these vectors.
    - all_years_strategy="per_year": group by year and cluster within each year
      (one clustering per year).
    """

    def __init__(
        self,
        data: str | Path | pd.DataFrame,
        metric: str,
        *,
        countries_only: bool = True,
        all_years_strategy: Literal["latest", "vector", "per_year"] | None = None,
        missing: Literal["drop", "fill"] = "drop",
        fill_value: float | None = None,
        random_state: int | None = None,
    ):
        """
        Parameters
        ----------
        data : path to country_indices.parquet or DataFrame with STANDARD_COLUMNS.
        metric : index_name to use (e.g. "Democracy Index (EIU)").
        countries_only : if True, restrict to rows with is_country == True.
        all_years_strategy : how to use years when data has multiple years for this metric.
            - "latest": one value per country (each country's latest year); no requirement that
              all countries share the same years. Use this for "latest_only" semantics.
            - "vector": one row per country, columns = years; one global clustering.
            - "per_year": one clustering per year (countries clustered within each year).
            If None and data has multiple years, fit() will ask (or you set it before fit).
        missing : how to handle NaNs in the metric matrix. "drop" = drop rows with any NaN;
            "fill" = fill with fill_value (e.g. 0 or column mean).
        fill_value : used when missing="fill". If None, use column mean per year.
        random_state : passed to KMeans (and similar) for reproducibility.
        """
        self._df = _ensure_df(data)
        self.metric = metric
        self.countries_only = countries_only
        self.all_years_strategy = all_years_strategy
        self.missing = missing
        self.fill_value = fill_value
        self.random_state = random_state

        self._sub = _filter_metric(self._df, metric, countries_only=countries_only)
        self._sub["year"] = pd.to_numeric(self._sub["year"], errors="coerce")
        self._has_multi_year = self._sub["year"].notna().any() and self._sub["year"].nunique() > 1

    def _matrix_latest(self) -> tuple[pd.DataFrame, np.ndarray]:
        """One value per country (latest year). Returns (country_info, values 1d)."""
        with_year = self._sub[self._sub["year"].notna()]
        if with_year.empty:
            # no year info: take first per country
            out = self._sub.drop_duplicates(subset=["country_id"], keep="first")
            X = out["index_value"].values.reshape(-1, 1)
            return out[["country_id", "country_name", "country_code"]].drop_duplicates("country_id"), X
        latest = with_year.loc[with_year.groupby("country_id")["year"].idxmax()]
        out = latest[["country_id", "country_name", "country_code"]].drop_duplicates("country_id")
        X = latest.set_index("country_id").loc[out["country_id"], "index_value"].values.reshape(-1, 1)
        return out, X

    def _matrix_vector(self) -> tuple[pd.DataFrame, np.ndarray]:
        """Country x year matrix (one vector per country)."""
        pivot = self._sub.pivot_table(
            index="country_id",
            columns="year",
            values="index_value",
            aggfunc="first",
        )
        if self.missing == "drop":
            pivot = pivot.dropna(how="any")
        else:
            if self.fill_value is not None:
                pivot = pivot.fillna(self.fill_value)
            else:
                pivot = pivot.fillna(pivot.mean())
        country_ids = pivot.index.tolist()
        info = (
            self._sub[["country_id", "country_name", "country_code"]]
            .drop_duplicates("country_id")
            .set_index("country_id")
            .loc[country_ids]
            .reset_index()
        )
        return info, pivot.values

    def _matrix_per_year(self, year: float | int) -> tuple[pd.DataFrame, np.ndarray]:
        """One value per country for a single year."""
        sub = self._sub[self._sub["year"] == year]
        sub = sub.drop_duplicates(subset=["country_id"], keep="first")
        info = sub[["country_id", "country_name", "country_code"]].copy()
        X = sub["index_value"].values.reshape(-1, 1)
        return info, X

    def _get_strategy(
        self,
        prompt_if_missing: bool = False,
    ) -> Literal["latest", "vector", "per_year"]:
        s = self.all_years_strategy
        if s == "latest":
            return "latest"
        if not self._has_multi_year:
            return "latest"
        if s is not None:
            return s
        if prompt_if_missing:
            print(
                "This metric has multiple years. How should we cluster?\n"
                "  latest   = one value per country (each country's latest year).\n"
                "  vector   = one clustering: each country is a vector (value per year).\n"
                "  per_year = one clustering per year (countries clustered within each year)."
            )
            while True:
                choice = input("Enter 'latest', 'vector', or 'per_year': ").strip().lower()
                if choice in ("latest", "vector", "per_year"):
                    self.all_years_strategy = choice
                    return choice
                print("Please enter 'latest', 'vector', or 'per_year'.")
        raise RuntimeError(
            "Data has multiple years for this metric. Set all_years_strategy to "
            '"latest" (one value per country, each country\'s latest year), '
            '"vector" (one clustering on country×year vectors), or "per_year" (one clustering per year), '
            "or call fit(prompt_if_missing=True) to be prompted."
        )

    def fit(
        self,
        n_clusters: int = 5,
        *,
        scale: bool = True,
        all_years_strategy: Literal["latest", "vector", "per_year"] | None = None,
        prompt_if_missing: bool = False,
    ) -> "CountryClusterer":
        """
        Fit clusterer. For all_years data, pass all_years_strategy here if not set in __init__.

        Parameters
        ----------
        n_clusters : number of clusters (passed to KMeans).
        scale : if True, standardize features before clustering.
        all_years_strategy : override instance default for this fit (only used when data has multiple years).
            Use "latest" to cluster on each country's latest value only, even when years differ across countries.
        prompt_if_missing : if True and data has multiple years and all_years_strategy is unset,
            prompt interactively for "vector" or "per_year".
        """
        if all_years_strategy is not None:
            self.all_years_strategy = all_years_strategy
        strategy = self._get_strategy(prompt_if_missing=prompt_if_missing)

        if strategy == "latest":
            info, X = self._matrix_latest()
            self._fitted_info_ = info
            self._fitted_X_ = X
            self._fitted_labels_key_ = None  # single set of labels
            self._scaler_ = StandardScaler() if scale else None
            X_sc = self._scaler_.fit_transform(X) if scale else X
            self._kmeans_ = KMeans(n_clusters=n_clusters, random_state=self.random_state, n_init=10).fit(X_sc)
            self._labels_ = self._kmeans_.labels_
            self._cluster_per_year_ = None
            return self

        if strategy == "vector":
            info, X = self._matrix_vector()
            self._fitted_info_ = info
            self._fitted_X_ = X
            self._fitted_labels_key_ = None
            self._scaler_ = StandardScaler() if scale else None
            X_sc = self._scaler_.fit_transform(X) if scale else X
            self._kmeans_ = KMeans(n_clusters=n_clusters, random_state=self.random_state, n_init=10).fit(X_sc)
            self._labels_ = self._kmeans_.labels_
            self._cluster_per_year_ = None
            return self

        # per_year
        years = self._sub["year"].dropna().unique()
        self._fitted_info_ = None
        self._fitted_X_ = None
        self._fitted_labels_key_ = "year"
        self._cluster_per_year_ = {}
        for y in sorted(years):
            info, X = self._matrix_per_year(y)
            if scale:
                sc = StandardScaler()
                X_sc = sc.fit_transform(X)
            else:
                X_sc = X
            km = KMeans(n_clusters=n_clusters, random_state=self.random_state, n_init=10).fit(X_sc)
            self._cluster_per_year_[y] = {"info": info, "labels": km.labels_}
        return self

    def get_labels(self) -> pd.DataFrame:
        """
        Return a DataFrame with country_id and cluster label(s).

        - For latest or vector: columns [country_id, country_name, country_code, cluster].
        - For per_year: columns [year, country_id, country_name, country_code, cluster].
        """
        if self._fitted_labels_key_ is None:
            out = self._fitted_info_.copy()
            out["cluster"] = self._labels_
            return out

        rows = []
        for year, payload in self._cluster_per_year_.items():
            info = payload["info"].copy()
            info["year"] = year
            info["cluster"] = payload["labels"]
            rows.append(info)
        return pd.concat(rows, ignore_index=True)

    def get_metric_matrix(self) -> pd.DataFrame | dict[float, pd.DataFrame]:
        """
        Return the matrix used for clustering (for inspection).

        - For latest or vector: one DataFrame (countries × 1 or countries × years).
        - For per_year: dict[year, DataFrame] (countries × 1 per year).
        """
        strategy = self._get_strategy()
        if strategy == "latest":
            info, X = self._matrix_latest()
            df = info.copy()
            df["value"] = X.ravel()
            return df
        if strategy == "vector":
            pivot = self._sub.pivot_table(
                index="country_id",
                columns="year",
                values="index_value",
                aggfunc="first",
            )
            if self.missing == "drop":
                pivot = pivot.dropna(how="any")
            else:
                pivot = pivot.fillna(self.fill_value if self.fill_value is not None else pivot.mean())
            return pivot
        # per_year
        years = self._sub["year"].dropna().unique()
        out = {}
        for y in sorted(years):
            info, X = self._matrix_per_year(y)
            df = info.copy()
            df["value"] = X.ravel()
            out[float(y)] = df
        return out


def cluster_countries(
    data: str | Path | pd.DataFrame,
    metric: str,
    n_clusters: int = 5,
    *,
    countries_only: bool = True,
    all_years_strategy: Literal["latest", "vector", "per_year"] | None = None,
    scale: bool = True,
    missing: Literal["drop", "fill"] = "drop",
    random_state: int | None = None,
) -> pd.DataFrame:
    """
    One-shot: load data, cluster by metric, return labels DataFrame.

    For all_years data you can set all_years_strategy:
    - "latest": one value per country (each country's latest year); no same-year requirement.
    - "vector": one clustering on (country × year) vectors.
    - "per_year": one clustering per year.
    """
    c = CountryClusterer(
        data=data,
        metric=metric,
        countries_only=countries_only,
        all_years_strategy=all_years_strategy,
        missing=missing,
        random_state=random_state,
    )
    c.fit(n_clusters=n_clusters, scale=scale, all_years_strategy=all_years_strategy)
    return c.get_labels()
