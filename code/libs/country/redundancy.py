"""
Cluster redundancy: direct-redundancy rule (greedy drop by degree).
Used to compute how many metrics are kept when dropping redundant ones by ARI/NMI threshold.
"""

from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd


def kept_and_dropped_direct(
    mat: pd.DataFrame | np.ndarray,
    threshold: float,
    names: list[str],
) -> tuple[int, list[str], list[str]]:
    """
    Direct redundancy: edges only where mat[i,j] >= threshold. Greedily drop the node with
    most edges until none left. Returns (n_kept, kept_list, dropped_list).
    """
    if hasattr(mat, "to_numpy"):
        mat = mat.to_numpy()
    n = mat.shape[0]
    edges: set[tuple[int, int]] = set()
    for i in range(n):
        for j in range(i + 1, n):
            if mat[i, j] >= threshold:
                edges.add((i, j))
    degree = [0] * n
    for (i, j) in edges:
        degree[i] += 1
        degree[j] += 1
    kept: set[int] = set(range(n))
    dropped: list[int] = []
    while edges:
        cand = [k for k in range(n) if k in kept and degree[k] > 0]
        if not cand:
            break
        i = max(cand, key=lambda k: degree[k])
        kept.discard(i)
        dropped.append(i)
        to_remove = [e for e in edges if i in e]
        for e in to_remove:
            edges.discard(e)
            j = e[0] if e[1] == i else e[1]
            degree[j] -= 1
        degree[i] = 0
    kept_list = [names[k] for k in sorted(kept)]
    dropped_list = [names[k] for k in dropped]
    return len(kept_list), kept_list, dropped_list


def compute_cluster_redundancy(
    similarity_eval: dict[str, dict],
    short_names: list[str],
    thresholds_tried: list[float] | None = None,
) -> tuple[pd.DataFrame, dict[str, dict[float, list[str]]], dict[str, dict[float, list[str]]]]:
    """
    Build summary table and kept/dropped lists by threshold and method (ARI, NMI, etc.).

    similarity_eval: e.g. {'ARI': {'df': ari_df, 'threshold': 0.8, ...}, 'NMI': {...}}
    short_names: list of metric codes (same order as rows/cols of df).
    thresholds_tried: list of thresholds to try; if None, uses 0.5..0.95 plus chosen thresholds from similarity_eval.

    Returns:
        (df_clusters_nonredundant, clusters_kept_by_threshold, clusters_dropped_by_threshold)
    """
    chosen = {m: obj["threshold"] for m, obj in similarity_eval.items()}
    if thresholds_tried is None:
        thresholds_tried = sorted(
            {0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0, *chosen.values()}
        )
    df = pd.DataFrame(
        index=pd.Index(thresholds_tried, name="threshold"),
        columns=pd.Index(list(similarity_eval.keys()), name="method"),
        dtype=int,
    )
    kept_by: dict[str, dict[float, list[str]]] = {m: {} for m in similarity_eval}
    dropped_by: dict[str, dict[float, list[str]]] = {m: {} for m in similarity_eval}
    for method, obj in similarity_eval.items():
        m = obj["df"].to_numpy()
        for th in thresholds_tried:
            n_kept, kept_list, dropped_list = kept_and_dropped_direct(m, th, short_names)
            df.loc[th, method] = n_kept
            kept_by[method][th] = kept_list
            dropped_by[method][th] = dropped_list
    return df, kept_by, dropped_by


def redundant_pairs_and_dfs(
    similarity_eval: dict[str, dict],
    short_names: list[str],
    display_label: Callable[[str], str],
) -> tuple[dict[str, list[tuple[str, str, float]]], dict[str, pd.DataFrame]]:
    """
    For each method (ARI, NMI), list pairs (metric_a, metric_b, value) with value >= threshold,
    and build a DataFrame for display.

    Returns (redundant_pairs, redundant_df) both keyed by method name.
    """
    n = len(short_names)
    redundant_pairs: dict[str, list[tuple[str, str, float]]] = {}
    redundant_df: dict[str, pd.DataFrame] = {}
    for method, obj in similarity_eval.items():
        mat = obj["df"].to_numpy()
        threshold = obj["threshold"]
        pairs = []
        for i in range(n):
            for j in range(i + 1, n):
                if mat[i, j] >= threshold:
                    pairs.append(
                        (
                            display_label(short_names[i]),
                            display_label(short_names[j]),
                            round(float(mat[i, j]), 3),
                        )
                    )
        redundant_pairs[method] = pairs
        redundant_df[method] = pd.DataFrame(
            pairs, columns=["metric_a", "metric_b", method]
        ).sort_values(method, ascending=False)
    return redundant_pairs, redundant_df


def compute_correlation_redundancy(
    corr_mat: pd.DataFrame,
    index_names: list[str] | None = None,
    thresholds_tried: list[float] | None = None,
) -> tuple[pd.DataFrame, dict[float, list[str]], dict[float, list[str]]]:
    """
    Direct-redundancy rule on |r|: edges where |r| >= threshold, greedy drop by degree.
    Returns (df_corr_nonredundant, corr_kept_by_threshold, corr_dropped_by_threshold).
    """
    if index_names is None:
        index_names = list(corr_mat.columns)
    mat_abs = corr_mat.abs().to_numpy().copy()
    np.fill_diagonal(mat_abs, 0.0)
    if thresholds_tried is None:
        thresholds_tried = [round(v, 2) for v in np.arange(0.5, 1.05, 0.05)]
    df = pd.DataFrame(
        index=pd.Index(thresholds_tried, name="|r| threshold"),
        columns=pd.Index(["n_groups"], name="method"),
        dtype=int,
    )
    kept_by: dict[float, list[str]] = {}
    dropped_by: dict[float, list[str]] = {}
    for th in thresholds_tried:
        n_kept, kept_list, dropped_list = kept_and_dropped_direct(mat_abs, th, index_names)
        df.loc[th, "n_groups"] = n_kept
        kept_by[th] = kept_list
        dropped_by[th] = dropped_list
    df.index = [f"|r| >= {th}" for th in thresholds_tried]
    df.index.name = "|r| threshold"
    df.rename(columns={"n_groups": "Indices kept"}, inplace=True)
    return df, kept_by, dropped_by


def correlation_redundant_pairs_df(
    corr_mat: pd.DataFrame,
    index_names: list[str] | None = None,
    threshold: float = 0.8,
    display_label: Callable[[str], str] | None = None,
) -> pd.DataFrame:
    """Pairs (index_a, index_b, r) with |r| >= threshold, sorted by |r| descending."""
    if index_names is None:
        index_names = list(corr_mat.columns)
    if display_label is None:
        display_label = lambda c: c
    n = len(index_names)
    pairs = []
    for i in range(n):
        for j in range(i + 1, n):
            r = corr_mat.iloc[i, j]
            if pd.notna(r) and abs(r) >= threshold:
                pairs.append(
                    (display_label(index_names[i]), display_label(index_names[j]), round(float(r), 3))
                )
    out = pd.DataFrame(pairs, columns=["index_a", "index_b", "r"])
    return out.sort_values("r", key=lambda x: x.abs(), ascending=False)
