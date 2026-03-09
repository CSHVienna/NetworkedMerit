"""Generic matrix visualizations: symmetric heatmaps (e.g. similarity, correlation)."""

from pathlib import Path
from typing import Optional

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


def plot_symmetric_heatmap(
    df: pd.DataFrame,
    *,
    title: str = "",
    cbar_label: str = "",
    save_path: Optional[Path | str] = None,
    show: bool = True,
    figsize: tuple[float, float] = (12, 12),
    cmap: str = "BrBG",
    center: float = 0,
    vmin: float = -0.2,
    vmax: float = 1,
    dpi: int = 150,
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
    if save_path is not None:
        fig.savefig(save_path, dpi=dpi, bbox_inches="tight")
    if show:
        plt.show()
    plt.close(fig)
    return fig
