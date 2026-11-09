"""
Cluster countries by similarity on a given index (metric).

Supports:
- latest_available: one value per country → cluster on that single value (or optionally
  load all_years and take latest yourself before clustering).
- all_years with strategy:
  - "vector": each country = vector of metric values (one per year); one global clustering.
  - "per_year": group by year, cluster countries within each year separately.
"""

from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.preprocessing import StandardScaler

from .normalize import resolve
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


def _standardize_country_labels(labels: list[str]) -> pd.DataFrame:
    """
    Standardize a list of country labels to match the project-wide schema.

    Returns a DataFrame with:
    [country_original, country_name, country_code, country_id, is_country]
    """
    rows: list[dict[str, object]] = []
    for raw in labels:
        raw_str = str(raw).strip()
        if not raw_str:
            continue
        resolved = resolve(raw_str)
        rows.append(
            {
                "country_original": raw_str,
                "country_name": resolved.country_name,
                "country_code": resolved.country_code,
                "country_id": resolved.country_id,
                "is_country": resolved.country_code is not None,
            }
        )
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(
            columns=["country_original", "country_name", "country_code", "country_id", "is_country"]
        )
    # Ensure stable ordering and uniqueness by country_id
    df = df.drop_duplicates(subset=["country_id"]).reset_index(drop=True)
    return df


def _standardize_country_codes(codes: list[str]) -> pd.DataFrame:
    """
    Standardize a list of ISO country codes to match the project-wide schema.

    Like _standardize_country_labels but passes values as country_code_original
    to resolve(), which is the proper path for ISO alpha-2/3 codes.

    Returns a DataFrame with:
    [country_original, country_name, country_code, country_id, is_country]
    """
    rows: list[dict[str, object]] = []
    for raw in codes:
        raw_str = str(raw).strip().upper()
        if not raw_str:
            continue
        resolved = resolve(raw_str, country_code_original=raw_str)
        rows.append(
            {
                "country_original": raw_str,
                "country_name": resolved.country_name,
                "country_code": resolved.country_code,
                "country_id": resolved.country_id,
                "is_country": resolved.country_code is not None,
            }
        )
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(
            columns=["country_original", "country_name", "country_code", "country_id", "is_country"]
        )
    df = df.drop_duplicates(subset=["country_id"]).reset_index(drop=True)
    return df


def _load_country_matrix(
    data: str | Path | pd.DataFrame,
    config: dict | None = None,
) -> tuple[pd.DataFrame, np.ndarray]:
    """
    Load a country×country matrix from CSV/XLSX/DataFrame.

    - Expects first row and first column to be country labels (or use config to set header row).
    - Ensures the matrix is square and index/columns refer to the same set of countries.
    - config: optional dict with parser options, e.g. xlsx_header_row (0-based row for header),
      xlsx_metric_column, csv_sep. Used when data is a path.

    Returns (country_info_df, matrix_ndarray) where country_info_df has standardized
    country fields and rows are aligned with the matrix order.
    """
    cfg = config or {}
    if isinstance(data, pd.DataFrame):
        df = data.copy()
    else:
        path = Path(data)
        suffix = path.suffix.lower()
        if suffix == ".csv":
            sep = cfg.get("csv_sep", ",")
            df = pd.read_csv(path, index_col=0, sep=sep)
        elif suffix in (".xls", ".xlsx"):
            header_row = cfg.get("xlsx_header_row", 0)
            df = pd.read_excel(path, header=header_row, index_col=0, engine="openpyxl")
        else:
            raise ValueError(f"Unsupported matrix file type: {suffix!r} (expected .csv or .xlsx).")    


    if df.shape[0] == 0 or df.shape[1] == 0:
        raise ValueError("Matrix is empty.")

    # Normalize headers: strip and ensure strings
    df.index = df.index.astype(str).str.strip()
    df.columns = df.columns.astype(str).str.strip()

    if df.shape[0] != df.shape[1]:
        raise ValueError(f"Matrix must be square, got shape {df.shape}.")

    index_labels = list(df.index)
    col_labels = list(df.columns)

    # Standardize to country_id so that variants ("Rep. Congo" vs "Rep. of Congo") match
    index_resolved = [resolve(r) for r in index_labels]
    col_resolved = [resolve(c) for c in col_labels]
    index_ids = [r.country_id for r in index_resolved]
    col_ids = [r.country_id for r in col_resolved]

    if set(index_ids) != set(col_ids):
        missing_in_cols = set(index_ids) - set(col_ids)
        missing_in_rows = set(col_ids) - set(index_ids)
        raise ValueError(
            "Matrix index and columns must refer to the same set of countries (after standardizing names). "
            f"Only in rows: {sorted(missing_in_cols)[:5]}{'...' if len(missing_in_cols) > 5 else ''}. "
            f"Only in columns: {sorted(missing_in_rows)[:5]}{'...' if len(missing_in_rows) > 5 else ''}."
        )

    unique_ids = sorted(set(index_ids))
    n = len(unique_ids)
    id_to_idx = {cid: i for i, cid in enumerate(unique_ids)}

    # Build matrix by country_id; average if duplicate raw labels map to same country
    matrix = np.zeros((n, n))
    count = np.zeros((n, n))
    for ri, id_i in enumerate(index_ids):
        for cj, id_j in enumerate(col_ids):
            ii, jj = id_to_idx[id_i], id_to_idx[id_j]
            val = df.iloc[ri, cj]
            if np.isfinite(val):
                matrix[ii, jj] += val
                count[ii, jj] += 1
    matrix = np.where(count > 0, matrix / np.maximum(count, 1), 0.0)

    # One row per country_id: take first resolved row for each id (for name/code)
    seen: set[str] = set()
    info_rows = []
    for res, cid in zip(index_resolved, index_ids):
        if cid not in seen:
            seen.add(cid)
            info_rows.append({
                "country_id": cid,
                "country_name": res.country_name,
                "country_code": res.country_code,
                "is_country": res.country_code is not None,
            })
    info = pd.DataFrame(info_rows).sort_values("country_id").reset_index(drop=True)

    return info, matrix


def _excel_engine(path: Path) -> str:
    """Use xlrd for .xls, openpyxl for .xlsx."""
    if path.suffix.lower() == ".xls":
        return "xlrd"
    return "openpyxl"


def _load_country_membership_table(
    data: str | Path | pd.DataFrame | None,
    *,
    config: dict | None = None,
    country_col: str | None = None,
    cluster_col: str | None = None,
    csv_sep: str | None = None,
) -> pd.DataFrame:
    """
    Load per-country cluster memberships from a flat table.

    Either pass a config dict (from get_membership_vectors()) or explicit
    country_col / cluster_col / csv_sep. If config is given and data is None,
    the file path is resolved from config["path"] under the country_indices
    base path.

    Expected table layout: one row per country; one column with country names,
    one column with cluster labels.

    Returns a DataFrame with [country_id, country_name, country_code, is_country, cluster].
    """
    country_code_col: str | None = None
    if config is not None:
        columns = config.get("columns", {})
        country_col = columns.get("country")
        country_code_col = columns.get("country_code")
        if not country_col and not country_code_col:
            raise ValueError("config columns must have 'country' or 'country_code'.")
        cluster_col = config.get("cluster_col")
        if cluster_col is None and config.get("value_columns"):
            cluster_col = config["value_columns"][0]["col"]
        if cluster_col is None:
            raise ValueError("config must have 'cluster_col' or value_columns[0]['col'].")
        csv_sep = config.get("csv_sep", ",")
        if data is None:
            from .config import get_base_path
            base = get_base_path()
            pattern = base / config["path"]
            files = sorted(pattern.parent.glob(pattern.name))
            if not files:
                raise FileNotFoundError(f"No file matching {pattern}")
            data = files[0]
    else:
        country_col = country_col or "Country Name"
        cluster_col = cluster_col or "Country Cluster"
        csv_sep = csv_sep if csv_sep is not None else ","
    if data is None:
        raise ValueError("data must be provided when config is not used.")

    # Determine which column identifies countries (name or code)
    id_col = country_col or country_code_col
    use_code = country_col is None and country_code_col is not None

    if isinstance(data, pd.DataFrame):
        df = data.copy()
    else:
        path = Path(data)
        suffix = path.suffix.lower()
        if suffix == ".csv":
            df = pd.read_csv(path, sep=csv_sep)
        elif suffix in (".xls", ".xlsx"):
            engine = _excel_engine(path)
            df = pd.read_excel(path, engine=engine)
        else:
            raise ValueError(f"Unsupported table file type: {suffix!r} (expected .csv, .xls, or .xlsx).")

    if id_col not in df.columns:
        raise ValueError(f"Country column {id_col!r} not found in table columns: {list(df.columns)}")
    if cluster_col not in df.columns:
        raise ValueError(f"Cluster column {cluster_col!r} not found in table columns: {list(df.columns)}")

    work = df[[id_col, cluster_col]].copy()
    work = work[work[cluster_col].notna()]
    work[id_col] = work[id_col].astype(str).str.strip()
    work[cluster_col] = work[cluster_col].astype(str).str.strip()
    work = work[work[id_col] != ""]
    work = work[work[cluster_col] != ""]
    if work.empty:
        raise ValueError("No valid (country, cluster) rows found in membership table.")

    if use_code:
        codes = work[id_col].tolist()
        info = _standardize_country_codes(codes)
    else:
        country_labels = work[id_col].tolist()
        info = _standardize_country_labels(country_labels)
    if info.empty:
        raise ValueError("No valid countries could be resolved from membership table.")

    work = work.rename(columns={id_col: "country_original"})
    work = work.drop_duplicates(subset=["country_original"])
    merged = info.merge(work[["country_original", cluster_col]], on="country_original", how="left")
    merged = merged.rename(columns={cluster_col: "cluster"})

    cols = ["country_id", "country_name", "country_code", "is_country", "cluster"]
    return merged[cols].copy()


class CountryClusterer:
    """
    Cluster countries by a given index (metric).

    For data with a single value per country (e.g. latest_available), clustering is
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
              all countries share the same years. Use this for "latest_available" semantics.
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


class CountryMatrixClusterer:
    """
    Cluster countries from a precomputed country×country distance or similarity matrix.

    This is separate from CountryClusterer (which clusters on scalar indices from
    country_indices.parquet) so that we do not interfere with existing workflows.
    """

    def __init__(
        self,
        matrix: np.ndarray,
        info: pd.DataFrame,
        *,
        matrix_kind: Literal["distance", "similarity"] = "distance",
        linkage: Literal["average", "complete", "single", "ward"] = "average",
    ):
        """
        Parameters
        ----------
        matrix : square numpy array with pairwise distances or similarities.
        info : DataFrame with at least [country_id, country_name, country_code];
            rows must correspond to matrix order.
        matrix_kind : 'distance' or 'similarity'. Similarity will be converted to a
            distance matrix internally (1 - normalized_similarity).
        linkage : linkage criterion for AgglomerativeClustering.
        """
        if matrix.shape[0] != matrix.shape[1]:
            raise ValueError(f"Matrix must be square, got {matrix.shape}.")
        self._raw_matrix = np.asarray(matrix, dtype=float)
        self.info = info.reset_index(drop=True).copy()
        self.matrix_kind = matrix_kind
        self.linkage = linkage

        if matrix_kind == "distance":
            self._distance_matrix = self._raw_matrix
        elif matrix_kind == "similarity":
            # Convert similarity to distance: scale to [0, 1] if needed and use 1 - sim.
            sim = self._raw_matrix
            sim_min = np.nanmin(sim)
            sim_max = np.nanmax(sim)
            if sim_max <= sim_min:
                # Degenerate case; fall back to 1 - sim as-is
                norm = sim
            else:
                norm = (sim - sim_min) / (sim_max - sim_min)
            self._distance_matrix = 1.0 - norm
        else:
            raise ValueError("matrix_kind must be 'distance' or 'similarity'.")

        self._labels_: np.ndarray | None = None
        self._model_: AgglomerativeClustering | None = None

    def fit(self, n_clusters: int = 5) -> "CountryMatrixClusterer":
        """
        Run agglomerative clustering on the precomputed distance matrix.

        Returns self to allow chaining.
        """
        model = AgglomerativeClustering(
            n_clusters=n_clusters,
            metric="precomputed",
            linkage=self.linkage,
        )
        labels = model.fit_predict(self._distance_matrix)
        self._model_ = model
        self._labels_ = labels
        return self

    def get_labels(self) -> pd.DataFrame:
        """
        Return a DataFrame with country_id and cluster label.

        Columns: [country_id, country_name, country_code, is_country, cluster]
        """
        if self._labels_ is None:
            raise RuntimeError("CountryMatrixClusterer.fit() must be called before get_labels().")
        out = self.info.copy()
        out["cluster"] = self._labels_
        cols = [c for c in ["country_id", "country_name", "country_code", "is_country", "cluster"] if c in out.columns]
        return out[cols]


def cluster_countries_from_matrix(
    data: str | Path | pd.DataFrame,
    n_clusters: int = 5,
    *,
    matrix_kind: Literal["distance", "similarity"] = "distance",
    linkage: Literal["average", "complete", "single", "ward"] = "average",
    config: dict | None = None,
) -> pd.DataFrame:
    """
    Convenience function: load a country×country matrix and return cluster labels.

    Parameters
    ----------
    data : path to CSV/XLSX file (with first row and first column as country names)
        or a pandas DataFrame with matching index/columns.
    n_clusters : number of clusters.
    matrix_kind : 'distance' (default) or 'similarity'.
    linkage : linkage criterion for AgglomerativeClustering.
    config : optional loader config (e.g. xlsx_header_row, csv_sep). If data is a path
        and config is None, a matching entry from get_similarity_matrices() is used when
        the path ends with the configured path.

    Returns
    -------
    DataFrame with [country_id, country_name, country_code, is_country, cluster].
    """
    if config is None and not isinstance(data, pd.DataFrame):
        from .config import get_base_path, get_similarity_matrices
        path = Path(data)
        base = get_base_path()
        for entry in get_similarity_matrices():
            entry_path = base / entry["path"]
            if path.resolve() == entry_path.resolve() or str(path).endswith(entry["path"].replace("\\", "/")):
                config = entry
                break
    info, matrix = _load_country_matrix(data, config=config)
    cm = CountryMatrixClusterer(matrix, info, matrix_kind=matrix_kind, linkage=linkage)
    cm.fit(n_clusters=n_clusters)
    return cm.get_labels()


def cluster_countries_from_membership_table(
    *,
    config: dict | None = None,
    data: str | Path | pd.DataFrame | None = None,
) -> pd.DataFrame:
    """
    Load pre-assigned cluster memberships from a country-level table.

    Use a config from get_membership_vectors() so column names and path come
    from config. Optionally pass data to override the file (path or DataFrame).

    Parameters
    ----------
    config : membership config dict (from get_membership_vectors()). Must have
        "path", "columns" (with "country" key), and "cluster_col" (or
        value_columns[0]["col"]). Optional: "csv_sep", "parser".
    data : optional path to CSV/XLS/XLSX or DataFrame. If None and config is
        given, the file is resolved from config["path"] under the country_indices
        base path. If config is None, data must be provided and default column
        names are used.

    Returns
    -------
    DataFrame with [country_id, country_name, country_code, is_country, cluster].

    The number of clusters is inferred from the unique values in the cluster
    column; there is no n_clusters parameter.
    """
    if config is None and data is None:
        raise ValueError("Either config or data must be provided.")
    return _load_country_membership_table(data, config=config)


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


def cluster_all_indices(
    df_latest: pd.DataFrame,
    index_codes: list[str] | None = None,
    n_clusters: int = 5,
    *,
    include_similarity_matrices: bool = True,
    include_membership_vectors: bool = True,
    countries_only: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Cluster countries across all index types and return the combined results.

    Runs three clustering strategies:
    1. Scalar indices — one KMeans clustering per index_code via CountryClusterer.
    2. Distance/similarity matrices — agglomerative clustering via cluster_countries_from_matrix.
    3. Pre-assigned membership tables — label import via cluster_countries_from_membership_table.

    Parameters
    ----------
    df_latest : DataFrame in standard schema (from CountryIndices.load).
    index_codes : which index_code values to cluster (strategy 1).
        If None, uses all unique index_codes in df_latest.
    n_clusters : number of clusters for strategies 1 and 2.
    include_similarity_matrices : run strategy 2 (distance matrices from config).
    include_membership_vectors : run strategy 3 (membership tables from config).
    countries_only : if True, restrict to rows with is_country == True.

    Returns
    -------
    (df_latest_clustered, df_countries_clustered)
        df_latest_clustered : df_latest (countries only) with cluster_<code> columns appended.
        df_countries_clustered : one row per country_id with all cluster_<code> columns.
            The is_country column is dropped from this frame.
    """
    from .config import get_base_path, get_membership_vectors, get_similarity_matrices

    if countries_only:
        df_work = df_latest.query("is_country == True").copy()
    else:
        df_work = df_latest.copy()

    df_countries = (
        df_work[["country_id", "country_name", "country_code", "country_short", "is_country"]]
        .drop_duplicates()
        .reset_index(drop=True)
        .set_index("country_id")
    )

    cluster_series_for_latest: dict[str, pd.Series] = {}
    cluster_series_for_countries: dict[str, pd.Series] = {}

    if index_codes is None:
        index_codes = list(df_latest["index_code"].unique())

    print(f"Clustering {len(index_codes)} indices ...")
    for ic in index_codes:
        col = f"cluster_{ic}"
        c = CountryClusterer(df_latest, metric=ic, all_years_strategy="latest")
        c.fit(n_clusters=n_clusters)
        labels = c.get_labels()

        cluster_series_for_latest[col] = labels.set_index(labels.index)["cluster"]
        cluster_series_for_countries[col] = (
            labels.set_index("country_id")["cluster"].rename(col)
        )

    if include_similarity_matrices:
        sim_cfgs = get_similarity_matrices()
        base = get_base_path()
        print(f"Adding {len(sim_cfgs)} clusters based on distance matrix ...")
        for cfg in sim_cfgs:
            labels = cluster_countries_from_matrix(
                str(base / cfg["path"]),
                n_clusters=n_clusters,
                config=cfg,
                linkage="average",
            )
            if countries_only and "is_country" in labels.columns:
                labels = labels.query("is_country == True").copy()
            col = f'cluster_{cfg["code"]}'
            cluster_series_for_countries[col] = (
                labels.set_index("country_id")["cluster"].rename(col)
            )

    if include_membership_vectors:
        mem_cfgs = get_membership_vectors()
        print(f"Adding {len(mem_cfgs)} clusters based on membership table …")
        for cfg in mem_cfgs:
            labels = cluster_countries_from_membership_table(config=cfg)
            if countries_only and "is_country" in labels.columns:
                labels = labels.query("is_country == True").copy()
            col = f'cluster_{cfg["name"]}'
            cluster_series_for_countries[col] = (
                labels.set_index("country_id")["cluster"].rename(col)
            )

    df_latest_clustered = df_work.copy()
    if cluster_series_for_latest:
        latest_clusters = pd.DataFrame(
            cluster_series_for_latest, index=df_latest_clustered.index
        )
        df_latest_clustered = pd.concat(
            [df_latest_clustered, latest_clusters], axis=1
        )

    df_countries_clustered = df_countries.copy()
    if cluster_series_for_countries:
        all_clusters = pd.concat(cluster_series_for_countries.values(), axis=1)
        df_countries_clustered = df_countries_clustered.join(all_clusters, how="left")

    df_countries_clustered.drop(columns=["is_country"], inplace=True)

    n_strategies = len(
        [c for c in df_countries_clustered.columns if c.startswith("cluster_")]
    )
    print(
        f"Done: {df_latest_clustered.shape[0]} rows in df_latest_clustered, "
        f"{df_countries_clustered.shape[0]} countries, "
        f"{n_strategies} clustering strategies."
    )

    return df_latest_clustered, df_countries_clustered
