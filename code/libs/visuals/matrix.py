"""Generic matrix visualizations: symmetric heatmaps (e.g. similarity, correlation)."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


def plot_symmetric_heatmap(
    df: pd.DataFrame,
    *,
    title: str = "",
    cbar_label: str = "",
    figsize: tuple[float, float] = (12, 12),
    cmap: str = "BrBG",
    center: float = 0,
    vmin: float = -0.2,
    vmax: float = 1,
) -> plt.Figure:
    """
    Plot a symmetric matrix as a heatmap with upper triangle masked.
    Useful for similarity (ARI, NMI) or correlation matrices.
    """
    mask_upper = np.triu(np.ones_like(df.to_numpy(), dtype=bool), k=1)
    fig, ax = plt.subplots(1, 1, figsize=figsize)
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
        cbar_kws={"shrink": 0.5, "label": cbar_label},
    )
    if title:
        ax.set_title(title)
    ax.tick_params(axis="x", rotation=90)
    plt.tight_layout()
    return fig
