"""Country-index visualizations: distributions, timeseries, correlation heatmaps, choropleths, heatmap→SVG."""

import io
import re
from pathlib import Path
from typing import Optional

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.express as px
import seaborn as sns
import matplotlib

def plot_metric_distribution(df, index_code, topk=None, hue=None, palette=None):
    dem = df[df["index_code"] == index_code].copy()
    dem = dem.sort_values("index_value", ascending=False)
    index_name = dem["index_name"].iloc[0]
    if topk is not None:
        dem = dem.head(topk)

    fig, ax = plt.subplots(figsize=(10, 8))
    if hue is not None and hue in dem.columns:
        unique_vals = dem[hue].dropna().unique()
        n = len(unique_vals)
        colors = sns.color_palette(palette or "husl", n_colors=n)
        val_to_color = dict(zip(unique_vals, colors))
        bar_colors = [val_to_color.get(v, (0.7, 0.7, 0.7)) for v in dem[hue]]
        ax.barh(dem["country_name"], dem["index_value"], color=bar_colors, alpha=0.8)
    else:
        ax.barh(dem["country_name"], dem["index_value"], color="steelblue", alpha=0.8)
    prefix = f'Top {topk} c' if topk is not None else 'C'
    ax.set_title(f"{prefix}ountries by {index_name}")
    ax.set_xlabel(index_name)
    ax.invert_yaxis()
    plt.tight_layout()
    plt.show()
    plt.close()

def plot_metric_timeseries(df, index_code, countries=None):
    # Timeseries: Democracy Index for a few countries
    dem_ts = df[df["index_code"] == index_code]
    index_name = dem_ts["index_name"].iloc[0]
    countries = ["Germany", "France", "United States", "United Kingdom", "Brazil"] if countries is None else countries
    dem_ts = dem_ts[dem_ts["country_name"].isin(countries)]
    dem_ts = dem_ts.sort_values("year")

    fig, ax = plt.subplots(figsize=(10, 5))
    for c in countries:
        sub = dem_ts[dem_ts["country_name"] == c]
        if not sub.empty:
            ax.plot(sub["year"], sub["index_value"], marker="o", label=c)
    ax.set_xlabel("Year")
    ax.set_ylabel(index_name)
    ax.set_title(f"{index_name} over time")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()


def plot_correlation_heatmap(
    corr_mat: pd.DataFrame,
    *,
    save_path: Optional[Path | str] = None,
    show: bool = True,
    ax: Optional[plt.Axes] = None,
    title: str = "Correlation between indices (pairwise complete; lower triangle)",
) -> plt.Figure:
    """Plot index×index correlation heatmap (upper triangle masked). Optionally save and/or show."""
    n_indices = len(corr_mat.columns)
    mask = np.triu(np.ones_like(corr_mat, dtype=bool), k=1)
    if ax is None:
        fig, ax = plt.subplots(figsize=(14, 12))
    else:
        fig = ax.figure
    sns.heatmap(
        corr_mat,
        mask=mask,
        cmap="RdBu_r",
        center=0,
        vmin=-1,
        vmax=1,
        square=True,
        linewidths=0.3,
        ax=ax,
        cbar_kws={"label": "Pearson r"},
    )
    ax.set_title(title)
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    if save_path is not None:
        fig.savefig(save_path, bbox_inches="tight")
    if show:
        plt.show()
    else:
        plt.close(fig)
    return fig


def _qualitative_colors_n(n: int, *, extended: bool = False) -> list[str]:
    """Return n distinct qualitative colors. If extended=True and n > 5, use a longer palette."""
    if not extended or n <= 5:
        return list(px.colors.qualitative.Set2[:n])
    # Chain qualitative palettes and deduplicate (order-preserving) for unique colors
    palettes = [
        px.colors.qualitative.Set1,
        px.colors.qualitative.Set2,
        px.colors.qualitative.Set3,
        px.colors.qualitative.Dark2,
        px.colors.qualitative.Pastel1,
        px.colors.qualitative.Pastel2,
        # px.colors.qualitative.Paired,
    ]
    seen = set()
    out = []
    for pal in palettes:
        for c in pal:
            if c not in seen:
                seen.add(c)
                out.append(c)
            if len(out) >= n:
                return out[:n]
    return out[:n]


def make_choropleth(
    df_countries_clustered: pd.DataFrame,
    cluster_col: str,
    *,
    height: int = 240,
    margin: int = 2,
) -> tuple:
    """Build a Plotly choropleth figure for one cluster column. Returns (fig, metric_display_name)."""
    label = "country_short" if "country_short" in df_countries_clustered.columns else "country_name"
    df_map = (
        df_countries_clustered.reset_index()[
            ["country_code", label, cluster_col]
        ]
        .dropna()
        .copy()
    )
    col_vals = df_map[cluster_col]
    col_numeric = pd.to_numeric(col_vals, errors="coerce")
    is_numeric_clusters = col_numeric.notna().all()
    if is_numeric_clusters:
        # Numeric cluster ids: "Cluster 0", "Cluster 1", ...
        unique_ints = sorted(col_numeric.dropna().unique().astype(int))
        df_map["cluster_cat"] = "Cluster " + col_vals.astype(int).astype(str)
        category_order = [f"Cluster {v}" for v in unique_ints]
    else:
        # String labels: use as-is (e.g. "Eastern Europe")
        df_map["cluster_cat"] = col_vals.astype(str)
        category_order = sorted(df_map["cluster_cat"].unique())
    n_clusters = len(category_order)
    # Default (≤5 classes or numeric): Set2. String labels with >5 classes: extended unique palette
    use_extended = not is_numeric_clusters and n_clusters > 5
    color_sequence = _qualitative_colors_n(n_clusters, extended=use_extended)
    metric_name = cluster_col.replace("cluster_", "").replace("_", " ")
    fig = px.choropleth(
        df_map,
        locations="country_code",
        color="cluster_cat",
        hover_name=label,
        title="",
        color_discrete_sequence=color_sequence,
        category_orders={"cluster_cat": category_order},
    )
    fig.update_layout(
        margin=dict(l=margin, r=margin, t=20, b=margin),
        height=height,
        font=dict(size=9),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=1.02,
            xanchor="center",
            x=0.5,
            font=dict(size=8),
        ),
        geo=dict(showframe=False, showcoastlines=True),
    )
    return fig, metric_name


def heatmap_to_inline_svg(
    df: pd.DataFrame,
    metric_code: str,
    title: str,
    *,
    figsize: tuple[float, float] = (10, 10),
    cmap: str = "BrBG",
    center: float = 0,
    vmin: float = -0.2,
    vmax: float = 1,
) -> str:
    """Render seaborn heatmap to inline SVG string (only the <svg> element). Symmetric matrix: mask upper triangle."""
    matplotlib.use("Agg")
    import matplotlib.pyplot as _plt
    fig, ax = _plt.subplots(1, 1, figsize=figsize)
    mask_upper = np.triu(np.ones_like(df.to_numpy(), dtype=bool), k=1)
    sns.heatmap(
        df,
        mask=mask_upper,
        ax=ax,
        cmap=cmap,
        center=center,
        vmin=vmin,
        vmax=vmax,
        square=True,
        xticklabels=True,
        yticklabels=True,
        cbar_kws={"shrink": 0.5, "label": metric_code},
    )
    ax.set_title(title)
    ax.tick_params(axis="x", rotation=90)
    _plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    _plt.close(fig)
    buf.seek(0)
    svg_str = buf.getvalue().decode("utf-8")
    match = re.search(r"<svg[\s\S]*</svg>", svg_str)
    return match.group(0) if match else svg_str


def correlation_heatmap_to_inline_svg(
    corr_mat: pd.DataFrame,
    *,
    figsize: tuple[float, float] = (12, 10),
) -> str:
    """Render correlation matrix heatmap to inline SVG for HTML report."""
    matplotlib.use("Agg")
    import matplotlib.pyplot as _plt
    fig, ax = _plt.subplots(figsize=figsize)
    mask = np.triu(np.ones_like(corr_mat, dtype=bool), k=1)
    sns.heatmap(
        corr_mat,
        mask=mask,
        ax=ax,
        cmap="RdBu_r",
        center=0,
        vmin=-1,
        vmax=1,
        square=True,
        linewidths=0.3,
        cbar_kws={"label": "Pearson r"},
    )
    ax.set_title("Correlation between indices (pairwise complete)")
    _plt.xticks(rotation=45, ha="right")
    _plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    _plt.close(fig)
    buf.seek(0)
    svg_str = buf.getvalue().decode("utf-8")
    match = re.search(r"<svg[\s\S]*</svg>", svg_str)
    return match.group(0) if match else svg_str