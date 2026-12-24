"""Country indices pipeline: load, cluster, correlate and report.

For each way of picking one year per country and index (`MODES`):
the standardized indices, the year-selection log, country clusters per index,
the countries x indices table, index correlations and the similarity of the
clusterings (ARI / NMI), plus an HTML report of it all. Run by
code/scripts_py/build_country_indices.py.
"""

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

from .api import CountryIndices
from .cluster import cluster_all_indices
from .readme_metadata import display_label
from .redundancy import (compute_cluster_redundancy, compute_correlation_redundancy,
                         correlation_redundant_pairs_df, redundant_pairs_and_dfs)

# mode -> label in the report (and order of the report)
MODES = {"latest_year": "Latest year",
         "latest_full_year": "Fullest recent year",
         "latest_available": "Latest available"}
LOAD_ORDER = ("latest_year", "latest_available", "latest_full_year")
SIMILARITY_TITLES = {"ARI": "Adjusted Rand Index (ARI)\n1 = same partition, 0 = random",
                     "NMI": "Normalized Mutual Information (NMI)\nhigher = more agreement"}


@dataclass
class ModeResults:
    """Everything computed for one mode."""
    indices: pd.DataFrame                 # standardized indices, one year per country
    year_selection: pd.DataFrame
    indices_clustered: pd.DataFrame = None
    countries_clustered: pd.DataFrame = None
    pivoted: pd.DataFrame = None          # countries x indices
    correlation: pd.DataFrame = None
    similarity: dict = field(default_factory=dict)   # {"ARI": df, "NMI": df}


def load_modes(cache_file: str | Path, k: int = 5) -> dict[str, ModeResults]:
    """Indices and year-selection log per mode (``k`` recent years tried for
    latest_full_year); built from the sources once and cached in ``cache_file``."""
    ci = CountryIndices()
    out = {}
    for mode in LOAD_ORDER:
        kwargs = {"k": k} if mode == "latest_full_year" else {}
        df = ci.load(mode=mode, cache_file=cache_file, **kwargs)
        out[mode] = ModeResults(df, ci.year_selection_log.copy())
        print(f"{mode}: {df.shape}, {df['index_code'].nunique()} indices")
    return out


def pivot_countries(df: pd.DataFrame) -> pd.DataFrame:
    """Countries (code, short name) x index codes."""
    return df.query("is_country == True").pivot_table(
        index=["country_code", "country_short"], columns="index_code", values="index_value")


def clustering_similarity(countries_clustered: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """ARI and NMI between every pair of clusterings, on the countries that have
    a label in all of them."""
    cluster_cols = [c for c in countries_clustered.columns if c.startswith("cluster_")]
    labels = countries_clustered[cluster_cols].dropna(how="any")
    print(f"Using {len(labels)} countries with labels for all {len(cluster_cols)} clusterings.")
    n = len(cluster_cols)
    ari, nmi = np.eye(n), np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            a, b = labels.iloc[:, i], labels.iloc[:, j]
            ari[i, j] = ari[j, i] = adjusted_rand_score(a, b)
            nmi[i, j] = nmi[j, i] = normalized_mutual_info_score(a, b, average_method="arithmetic")
    names = [c.replace("cluster_", "") for c in cluster_cols]
    return {"ARI": pd.DataFrame(ari, index=names, columns=names),
            "NMI": pd.DataFrame(nmi, index=names, columns=names)}


def analyse(results: dict[str, ModeResults], n_clusters: int = 5, seed: int | None = 42) -> None:
    """Clusters, countries x indices table, correlations and clustering
    similarity of every mode (filled in place). ``seed`` fixes the KMeans
    initialization (None: different clusters on every run)."""
    for mode, r in results.items():
        print(f"--- clustering {mode}")
        r.indices_clustered, r.countries_clustered = cluster_all_indices(
            r.indices, n_clusters=n_clusters, random_state=seed)
    for r in results.values():
        r.pivoted = pivot_countries(r.indices_clustered)
        # pairwise-complete Pearson r, at least 10 countries per pair
        r.correlation = r.pivoted.astype(float, errors="ignore").corr(method="pearson", min_periods=10)
    for mode, r in results.items():
        print(f"--- clustering similarity {mode}")
        r.similarity = clustering_similarity(r.countries_clustered)


def similarity_eval(r: ModeResults, threshold: float = 0.8) -> dict:
    """ARI / NMI matrices with the redundancy threshold, as the redundancy
    functions and the report expect them."""
    return {m: {"df": df, "threshold": threshold, "title": SIMILARITY_TITLES[m]}
            for m, df in r.similarity.items()}


def redundancy(results: dict[str, ModeResults], r_threshold: float = 0.8,
               similarity_threshold: float = 0.8) -> dict[str, dict]:
    """Indices kept when dropping redundant ones (by |r|, ARI and NMI), per mode,
    with the redundant pairs at the chosen thresholds."""
    out = {}
    for mode, r in results.items():
        code_to_name = r.indices.drop_duplicates("index_code").set_index("index_code")["index_name"].to_dict()
        label = lambda c: display_label(c, code_to_name)  # noqa: E731
        index_names = list(r.correlation.columns)
        corr_nonredundant, corr_kept, _ = compute_correlation_redundancy(r.correlation, index_names)
        short_names = [c.replace("cluster_", "") for c in r.countries_clustered.columns
                       if c.startswith("cluster_")]
        sim = similarity_eval(r, similarity_threshold)
        clusters_nonredundant, clusters_kept, _ = compute_cluster_redundancy(sim, short_names)
        out[mode] = dict(
            corr_nonredundant=corr_nonredundant, corr_kept=corr_kept,
            corr_pairs=correlation_redundant_pairs_df(r.correlation, index_names,
                                                      threshold=r_threshold, display_label=label),
            clusters_nonredundant=clusters_nonredundant, clusters_kept=clusters_kept,
            cluster_pairs=redundant_pairs_and_dfs(sim, short_names, label)[1],
        )
    return out
