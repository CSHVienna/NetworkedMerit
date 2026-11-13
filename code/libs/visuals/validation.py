"""Figures of the validation of the inferred demographics (SI)."""

import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from libs.survey.validation import QUESTIONS, SAMPLE_LABELS
from libs.utils.constants import COMPARE_COLOR, GRID_COLOR, MAIN_COLOR, REFERENCE_COLOR, TEXT_COLOR
from libs.visuals.style import FIG_WIDTH, fontsize, percent_formatter, style_axis

# Fonts and line widths come from `paper.mplstyle` (`style.set_paper_style`);
# figure sizes are printed sizes.
SECONDARY_COLOR = "#9aa7b4"     # the sample not quoted in the paper
BASELINE_COLOR = "#7a7a7a"
CMAP = LinearSegmentedColormap.from_list("main", ["#ffffff", MAIN_COLOR])
UNDER, OVER = MAIN_COLOR, COMPARE_COLOR   # inference under- / over-counts


def _style_dot_axis(ax):
    """Shared look of the dot plots: x grid, no frame but the bottom axis."""
    ax.xaxis.grid(True, color=GRID_COLOR)
    ax.set_axisbelow(True)
    style_axis(ax, hide=("top", "right", "left"))
    ax.tick_params(axis="y", length=0)


def plot_accuracy(summary: pd.DataFrame, samples: list[str], main_sample: str) -> plt.Figure:
    """Accuracy with its 95% CI and the baseline, per question and sample;
    the main sample is highlighted and annotated in bold."""
    S = summary.set_index(["question", "sample"])
    rows = [(q, s) for q in QUESTIONS for s in samples]
    fig, ax = plt.subplots(figsize=(FIG_WIDTH["double"], 0.37 * len(QUESTIONS) * len(samples) + 0.7))
    # questions as blocks separated by a gap, top to bottom
    y = (np.arange(len(rows))[::-1]
         + np.repeat(np.arange(len(QUESTIONS))[::-1] * 0.7, len(samples)))
    for yi, (q, s) in zip(y, rows):
        r = S.loc[(q, s)]
        main = s == main_sample
        color = MAIN_COLOR if main else SECONDARY_COLOR
        ax.plot([r["CI low"], r["CI high"]], [yi, yi], color=color, lw=1.4, solid_capstyle="round")
        ax.plot(r["accuracy"], yi, "o", ms=5 if main else 4, color=color,
                mec="white", mew=0.7, zorder=3)
        ax.plot(r["baseline"], yi, "|", ms=7, mew=1.1, color=BASELINE_COLOR, zorder=2)
        ax.annotate(f"{r['accuracy']:.1%}  κ={r['kappa']:.2f}  n={int(r['n']):,}",
                    (1.0, yi), xycoords=("axes fraction", "data"), xytext=(4, 0),
                    textcoords="offset points", va="center", fontsize=fontsize("xtick.labelsize", 0.92),
                    color=TEXT_COLOR, fontweight="bold" if main else "normal")
    ax.set_yticks(y)
    ax.set_yticklabels([f"{QUESTIONS[q]} · {SAMPLE_LABELS[s].lower()}" for q, s in rows])
    ax.set_xlim(0.3, 1.0)
    ax.xaxis.set_major_formatter(percent_formatter())
    ax.set_xlabel("Inferred = self-reported (accuracy, 95% CI)")
    _style_dot_axis(ax)
    ax.plot([], [], "o", color=MAIN_COLOR, label="Accuracy")
    ax.plot([], [], "|", ms=7, mew=1.1, color=BASELINE_COLOR,
            label="Baseline: always the most common reported category")
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    fig.tight_layout()
    return fig


def plot_confusion(ax, counts: pd.DataFrame, xlabel: str, ylabel: str) -> None:
    """Row-normalized confusion matrix (share and count per cell)."""
    shares = counts.div(counts.sum(axis=1), axis=0)
    ax.imshow(shares.to_numpy(), cmap=CMAP, vmin=0, vmax=1, aspect="auto")
    for i in range(shares.shape[0]):
        for j in range(shares.shape[1]):
            v = shares.iat[i, j]
            ax.text(j, i, f"{v:.0%}\n({counts.iat[i, j]:,})", ha="center", va="center",
                    fontsize=fontsize("xtick.labelsize", 0.85), color="white" if v > 0.6 else TEXT_COLOR)
    ax.set_xticks(range(shares.shape[1]))
    ax.set_xticklabels(shares.columns, rotation=30, ha="right")
    ax.set_yticks(range(shares.shape[0]))
    ax.set_yticklabels([f"{r} (n={n:,})" for r, n in zip(shares.index, counts.sum(axis=1))])
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.tick_params(length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)


def plot_confusions(gender: pd.DataFrame, ethnicity: pd.DataFrame) -> plt.Figure:
    """Gender (SD1) and ethnicity (SD7) confusion matrices side by side."""
    fig, axes = plt.subplots(1, 2, figsize=(FIG_WIDTH["full"], 2.6), gridspec_kw={"width_ratios": [3, 4]})
    plot_confusion(axes[0], gender, "Inferred gender", "Self-reported gender (SD1)")
    plot_confusion(axes[1], ethnicity, "Inferred race", "Self-reported ethnicity (SD7)")
    fig.tight_layout()
    return fig


def plot_country_precision_recall(pc: pd.DataFrame) -> plt.Figure:
    """Recall and precision per country of residence (SD4), joined by a bar."""
    fig, ax = plt.subplots(figsize=(FIG_WIDTH["double"], 0.2 * len(pc) + 0.75))
    yy = np.arange(len(pc))
    lo, hi = pc[["precision", "recall"]].min(axis=1), pc[["precision", "recall"]].max(axis=1)
    ax.hlines(yy, lo, hi, color=GRID_COLOR, lw=1.4)
    ax.plot(pc["recall"], yy, "o", color=MAIN_COLOR, ms=4.5, label="Recall", zorder=3)
    ax.plot(pc["precision"], yy, "D", color=COMPARE_COLOR, ms=3.8, label="Precision", zorder=3)
    ax.set_yticks(yy)
    ax.set_yticklabels([f"{c} (n={int(n)})" for c, n in zip(pc.index, pc["support"])])
    ax.set_xlim(min(0.5, lo.min() - 0.05), 1.01)
    ax.xaxis.set_major_formatter(percent_formatter())
    ax.set_xlabel("Affiliation country vs self-reported country of residence (SD4)")
    _style_dot_axis(ax)
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    fig.tight_layout()
    return fig


def difference_limit(share_tables: dict) -> int:
    """Shared x-limit (pp) of the share-difference panels."""
    return max(4, math.ceil(max(t["difference (pp)"].abs().max()
                                for t in share_tables.values()) + 1.5))


def plot_differences(ax, t: pd.DataFrame, xlabel: str, limit: float) -> None:
    """Inferred minus reported share (pp) per category; both shares on the right."""
    yy = np.arange(len(t))[::-1]
    d = t["difference (pp)"].round(1)
    ax.barh(yy, d, height=0.6, color=[OVER if v > 0 else UNDER for v in d],
            edgecolor="white", linewidth=0.5)
    for yi, (_, r) in zip(yy, t.iterrows()):
        ax.annotate(f"{100 * r['reported']:.1f}% → {100 * r['inferred']:.1f}%",
                    (1.0, yi), xycoords=("axes fraction", "data"), xytext=(3, 0),
                    textcoords="offset points", ha="left", va="center",
                    fontsize=fontsize("xtick.labelsize", 0.85), color=TEXT_COLOR)
    ax.axvline(0, color=REFERENCE_COLOR, lw=0.5)
    ax.set_yticks(yy)
    ax.set_yticklabels(t.index)
    ax.set_xlim(-limit, limit)
    ax.set_xlabel(xlabel)
    _style_dot_axis(ax)


def plot_share_differences(share_tables: dict) -> plt.Figure:
    """One difference panel per question, on the same scale."""
    limit = difference_limit(share_tables)
    fig, axes = plt.subplots(1, len(share_tables), figsize=(FIG_WIDTH["full"], 2.3))
    for ax, (q, t) in zip(axes, share_tables.items()):
        plot_differences(ax, t, f"{QUESTIONS[q]}: inferred − reported (pp)", limit)
    fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=UNDER),
                        plt.Rectangle((0, 0), 1, 1, color=OVER)],
               labels=["Inference under-counts", "Inference over-counts"],
               frameon=False, loc="lower center", ncol=2, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout()
    return fig
