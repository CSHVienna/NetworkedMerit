"""Grid of the Figure 3 p-values before and after the Benjamini-Hochberg correction."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

from libs.visuals.style import FIG_WIDTH, fontsize

# Cell color per status (`libs.effects.multiple_testing.STATUSES`).
STATUS_COLORS = {"significant": "#2a6fb0", "lost after BH": "#e8a33d",
                 "not significant": "#e6e6e6"}


def _fmt_p(v: float) -> str:
    return "<.001" if v < .001 else f"{v:.3f}".lstrip("0")


def plot_pvalue_grid(df: pd.DataFrame, line_order: list[str], dimensions: list[str]) -> plt.Figure:
    """One cell per line (rows) and dimension (columns): "uncorrected p / BH p",
    colored by status (`libs.effects.multiple_testing.bh_table` output)."""
    grid = {col: df.pivot(index="line", columns="dimension", values=col).loc[line_order, dimensions]
            for col in ("status", "p", "p_bh")}

    fig, ax = plt.subplots(figsize=(FIG_WIDTH["double"], 5.4))   # printed size
    for i in range(len(line_order)):
        for j in range(len(dimensions)):
            status = grid["status"].iloc[i, j]
            ax.add_patch(plt.Rectangle((j, i), 1, 1, fc=STATUS_COLORS[status], ec="white", lw=1))
            ax.text(j + .5, i + .5, f"{_fmt_p(grid['p'].iloc[i, j])} / {_fmt_p(grid['p_bh'].iloc[i, j])}",
                    ha="center", va="center", fontsize=fontsize("xtick.labelsize", 0.92),
                    color="white" if status == "significant" else "#222")

    # lines as rows (top to bottom), dimensions as columns on top
    ax.set(xlim=(0, len(dimensions)), ylim=(len(line_order), 0),
           xticks=np.arange(len(dimensions)) + .5, yticks=np.arange(len(line_order)) + .5)
    ax.set_xticklabels(dimensions)
    ax.set_yticklabels(line_order)
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.legend(handles=[Patch(fc=c, label=s) for s, c in STATUS_COLORS.items()],
              loc="upper center", bbox_to_anchor=(.5, -.01), ncol=3, frameon=False)
    fig.tight_layout()
    return fig
