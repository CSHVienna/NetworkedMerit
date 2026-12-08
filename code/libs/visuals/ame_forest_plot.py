"""Figure 2: forest plot of the overall average marginal effects (AME)."""

import matplotlib.pyplot as plt
import matplotlib.transforms as transforms
from matplotlib.lines import Line2D

from libs.effects.contrasts import sort_contrasts
from libs.effects.loaders import normalize_fig2
from libs.utils.constants import (CONTRAST_DISPLAY_LABELS, GROUP_COLORS, REFERENCE_COLOR, SIGNAL_GROUPS,
                                  SIGNAL_IDS, SIGNAL_LABELS)
from libs.visuals.style import FIG_WIDTH, fontsize, tint

TITLE = "Overall average marginal effects (AME)"


def plot_ame_forest(df, figsize=(FIG_WIDTH["full"], 5.25), xlim=(-0.32, 0.32),
                    group_label_align="center", group_legend=False, signal_ids=False,
                    group_colors=GROUP_COLORS, signal_groups=SIGNAL_GROUPS):
    """AME with its CI per level, grouped by signal and signal group (domain).

    ``df``: `libs.effects.load_fig2` output (or fig2.csv as read). Groups and
    signals follow ``signal_groups`` and the levels of a signal `CONTRAST_ORDER`,
    so rows are in the order of the Figure 3 legend. Levels are
    striped in a light tint of their group color. ``signal_ids`` prefixes each
    signal name with its Figure 3 ID ("R1: Broker advantage"). ``group_legend`` shows the
    groups as a legend on top instead of a column of names on the left,
    placed at the "center" or "top" of their rows (``group_label_align``).
    Sizes are printed sizes: fonts from `paper.mplstyle`, figsize in inches.
    Returns (fig, ax).
    """
    df = normalize_fig2(df)
    fig, ax = plt.subplots(figsize=figsize)

    # --- vertical layout: a header row per signal, one row per level ---------
    rows, group_headers, subgroup_headers = [], [], []
    y = 0
    for domain, signals in signal_groups.items():
        group_start, first_row_y, last_row_y = y, None, None
        stripe = 0  # zebra index, reset per group
        for signal in signals:
            subgroup_headers.append((y, domain, signal))
            y += 0.9
            sub = sort_contrasts(df[(df["domain"] == domain) & (df["signal"] == signal)], "level")
            for _, r in sub.iterrows():
                rows.append((y, r, stripe))
                stripe += 1
                first_row_y = y if first_row_y is None else first_row_y
                last_row_y = y
                y += 1.0
            y += 0.45
        # group label anchor: centred over its rows, or at the first row
        if first_row_y is None:
            label_y = group_start
        elif group_label_align == "top":
            label_y = first_row_y
        else:
            label_y = (first_row_y + last_row_y) / 2.0
        group_headers.append((label_y, domain))
        y += 1.25

    # --- zebra striping: alternating light group color / white rows ----------
    for yy, r, stripe in rows:
        if stripe % 2 == 0:
            ax.axhspan(yy - 0.5, yy + 0.5, color=tint(group_colors[r["domain"]], 0.05),
                       zorder=0, linewidth=0)

    # --- estimates and CIs ----------------------------------------------------
    for yy, r, _ in rows:
        color = group_colors[r["domain"]]
        ame = r["ame"]
        ax.errorbar(ame, yy, xerr=[[ame - r["ci_low"]], [r["ci_high"] - ame]],
                    fmt="o", color=color, ecolor=color, markersize=4,
                    elinewidth=1.2, capsize=2, capthick=1.2, zorder=3)
    ax.axvline(0, color=REFERENCE_COLOR, linewidth=0.6, zorder=1)   # zero reference
    ax.set_yticks([yy for yy, _, _ in rows])
    ax.set_yticklabels([CONTRAST_DISPLAY_LABELS.get(r["level"], r["level"]) for _, r, _ in rows],
                       fontsize=fontsize(), ha="right")

    # --- group names: legend on top, or a left column -------------------------
    label_transform = transforms.blended_transform_factory(ax.transAxes, ax.transData)
    if group_legend:
        handles = [Line2D([0], [0], marker="o", linestyle="none", color=group_colors[d],
                          markersize=5, label=d) for d in signal_groups]
        legend = ax.legend(handles=handles, ncol=3, loc="lower center",
                           bbox_to_anchor=(0.5, 1.0), frameon=False, handletextpad=0.4,
                           columnspacing=1.6, fontsize=fontsize("axes.titlesize"))
        for text, domain in zip(legend.get_texts(), signal_groups):
            text.set_color(group_colors[domain])
            text.set_fontweight("bold")
    else:
        for yy, domain in group_headers:
            ax.text(-0.55, yy, domain.replace(" ", "\n"), transform=label_transform,
                    color=group_colors[domain], fontsize=fontsize("axes.titlesize"), fontweight="bold",
                    ha="right", va="center", linespacing=1.1, clip_on=False)

    # --- signal names: bold sub-headers above their levels --------------------
    for yy, domain, signal in subgroup_headers:
        name = SIGNAL_LABELS.get(signal, signal)
        ax.text(-0.01, yy, f"{SIGNAL_IDS[signal]}: {name}" if signal_ids else name,
                transform=label_transform,
                color=group_colors[domain], fontsize=fontsize(), fontweight="bold",
                ha="right", va="center", clip_on=False)

    # --- axes -------------------------------------------------------------------
    ax.set_xlim(*xlim)
    ax.set_xlabel("AME: change in probability of selection")
    ax.invert_yaxis()
    for spine in ["top", "right", "left"]:
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_alpha(0.45)
    ax.tick_params(axis="y", length=0)
    # without the left group column the labels need less room
    fig.subplots_adjust(left=0.34 if group_legend else 0.52, right=0.98, bottom=0.08,
                        top=0.94 if group_legend else 0.98)
    return fig, ax
