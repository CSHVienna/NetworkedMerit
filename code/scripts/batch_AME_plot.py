"""Reusable plotting for conditional Average Marginal Effects (AME).

`plot_ame` draws one subplot per `subplot_col` value (e.g. each cultural
`index_name`). Within each subplot it plots one line per
(group, intensity) combination: the *group* (`facet_label`) sets the color,
the *intensity* (`contrast_label`) sets the shade -- "positive" contrasts
(much more / worked / same / graduated / lives / referred) are drawn opaque,
"negative" ones (not / does not / different) faded. A 95% CI band is shaded
between `conf_low_col`/`conf_high_col`.

Almost everything is an argument: which columns define the groups, the x/y
axes, the confidence interval, plus rename mappings, figure size, and whether
to show all / only positive / only negative contrasts (`values_to_show`). The
legend sits to the right of the figure, grouped by facet with one entry per
contrast.
"""

from __future__ import annotations

from csv import Error
import itertools

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
import seaborn as sns

# Default tableau-style palette reused from batch_AME_structured.py
_DEFAULT_PALETTE = [
    "#1267B3", "#FF7F0E", "#16A03A", "#E51A2D",
    "#8C3F22", "#8E63C7", "#FF66B3", "#D8A700",
    "#17BECF", "#7F7F7F", "#BCBD22", "#9467BD",
]

# Substrings that mark a "positive" contrast (the signal is present / stronger).
_POSITIVE_KEYWORDS = (
    "much more", "worked with", "same gender",
    "graduated", "lives in", "referred by",
)
# Prefixes that force a contrast to be treated as negative, even if it happens
# to contain a positive keyword (e.g. "Does not live in same country").
_NEGATIVE_PREFIXES = ("not ", "does not", "different")


def is_positive_contrast(label: str) -> bool:
    """Default rule deciding whether a contrast label is a "positive" one."""
    s = str(label).strip().lower()
    if s.startswith(_NEGATIVE_PREFIXES):
        return False
    return any(kw in s for kw in _POSITIVE_KEYWORDS)


# Ordered prefixes -> ID suffix, for signals measured on a 4-level scale
# ("Much more citations" ... "Much less citations"). Checked before the
# positive/negative keyword rule, which only knows two levels.
_LEVEL_SUFFIXES = (
    ("much more", "++"),
    ("much less", "--"),
    ("more", "+"),
    ("less", "-"),
)


def contrast_suffix(label: str) -> str:
    """Sign suffix appended to a group ID so every drawn line is identifiable.

    Two-level signals get ``+`` / ``-`` (e.g. R1+ "Referred by someone trusted",
    R1- "Not referred by someone trusted"); four-level ones get
    ``++ / + / - / --`` (A1++ "Much more citations", A1+ "More citations",
    A1- "Less citations", A1-- "Much less citations").
    """
    s = str(label).strip().lower()
    for prefix, suffix in _LEVEL_SUFFIXES:
        if s.startswith(prefix):
            return suffix
    return "+" if is_positive_contrast(label) else "-"


def _resolve(mapping, key):
    """Look a key up in an optional rename mapping, falling back to the key."""
    if mapping is None:
        return key
    return mapping.get(key, key)


def plot_ame(
    data,
    *,
    subplot_col="index_name",
    x_col="cultural_index",
    y_col="estimate",
    conf_low_col="conf_low",
    conf_high_col="conf_high",
    group_col="facet_label",
    intensity_col="contrast_label",
    # which lines to draw
    values_to_show="all",                 # "all" | "positive" | "negative"
    positive_labels=None,       # iterable of intensity values that count as
                                # "positive"; if None, `is_positive_contrast`
                                # is used
    significance_col=None,      # optional bool column; when given it (not the
                                # positive/negative keywords) decides
                                # opaque/faded: rows that are False are drawn
                                # faded and their ID label is dimmed
    # styling
    palette=None,               # dict {group_value: color} or list of colors
    supergroups=None,           # {supergroup_label: [group_value, ...]} -> all
                                # groups in a supergroup share one color and are
                                # told apart by line style
    supergroup_colors=None,     # {supergroup_label: color} (auto if None)
    linestyles=None,            # {group_value: linestyle}; auto-cycled within
                                # each supergroup when None
    # short IDs (e.g. R1, G2, A3) shown in the legend and on the lines
    group_ids=None,             # {group_value: id}; auto-built from supergroups
    supergroup_id_prefix=None,  # {supergroup_label: letter} for auto IDs
    line_ids=False,             # annotate each line with its ID on the plot
    line_id_pos="end",          # "end" | "start"
    id_fontsize=12.5,
    id_faded_alpha=0.2,         # alpha of the ID label for non-significant
                                # (faded) groups when `significance_col` is used
    positive_alpha=1.0,
    negative_alpha=0.35,
    linewidth=2.0,
    show_ci=True,
    ci_alpha=0.15,
    zero_line=True,             # draw the horizontal reference line at y=0
    figsize=(16, 7),
    ncols=None,
    sort_x=True,
    sharey=True,
    font_scale=1.0,             # multiply every font size (titles, axis labels,
                                # legend, line IDs) by this factor
    # rename mappings (all optional dicts)
    subplot_titles=None,        # {subplot_value: title}
    group_labels=None,          # {group_value: legend header}
    intensity_labels=None,      # {intensity_value: legend entry}
    x_label=None,               # str, or {subplot_value: xlabel}
    y_label="AME",
    # ordering
    subplot_order=None,
    group_order=None,
    legend_title=None,
    legend_loc="right",         # "right": vertical legend beside the figure
                                # (default, unchanged). "top": horizontal legend
                                # above the figure, one column per supergroup.
):
    """Plot conditional AME lines, one subplot per ``subplot_col`` value.

    Returns ``(fig, axes_by_subplot)`` where ``axes_by_subplot`` maps each
    subplot value to its Axes.
    """
    df = data.copy()

    # --- font sizes: one scale knob applied to every text element ----------
    # Explicit `fontsize=` args override rcParams/seaborn context, so we scale
    # each base size here rather than relying on a global setting.
    title_fs = 17 * font_scale
    xlabel_fs = 16 * font_scale
    ylabel_fs = 17 * font_scale
    legend_fs = 14 * font_scale
    id_fs = id_fontsize * font_scale

    # --- decide which contrasts count as "positive" -----------------------
    if positive_labels is not None:
        positive_set = set(positive_labels)
        positive_mask = df[intensity_col].isin(positive_set)
    else:
        positive_mask = df[intensity_col].map(is_positive_contrast)
    df["_is_positive"] = positive_mask

    # Significance is independent of the positive/negative distinction: it
    # never affects `values_to_show`, it only fades non-significant lines and
    # their ID labels. Absent a column, everything is treated as significant.
    if significance_col is not None:
        df["_sig"] = df[significance_col].astype(bool)
    else:
        df["_sig"] = True

    if values_to_show == "positive":
        df = df[df["_is_positive"]]
    elif values_to_show == "negative":
        df = df[~df["_is_positive"]]
    elif values_to_show != "all":
        raise ValueError(
            "values_to_show must be one of 'all', 'positive', 'negative'"
        )

    if df.empty:
        raise ValueError("No rows to plot after applying `values_to_show` filter.")

    # --- ordering of subplots and color groups ----------------------------
    if subplot_order is None:
        subplot_order = list(dict.fromkeys(df[subplot_col]))
    if group_order is None:
        group_order = list(dict.fromkeys(df[group_col]))

    # --- color + line style per group -------------------------------------
    # Supergroups take precedence: every group inside a supergroup gets the
    # same color, and is distinguished by an auto-cycled line style.
    if supergroups is not None:
        color_of, linestyle_of, group_order = _derive_supergroup_styles(
            supergroups, supergroup_colors, linestyles, group_order,
        )
    else:
        if palette is None:
            cycle = itertools.cycle(_DEFAULT_PALETTE)
            color_of = {g: next(cycle) for g in group_order}
        elif isinstance(palette, dict):
            color_of = palette
        else:  # assume a list/sequence of colors
            color_of = {g: c for g, c in zip(group_order, palette)}
        linestyle_of = dict(linestyles or {})

    # --- short IDs per group (R1, G2, ...) --------------------------------
    id_of = _build_group_ids(group_ids, supergroups, supergroup_id_prefix,
                             group_order)

    # --- one ID per drawn line -------------------------------------------
    # A group whose contrasts all collapse to a single drawn line keeps its bare
    # ID (R1). As soon as more than one line of the same group is drawn -- which
    # is always the case for `values_to_show="all"` -- every line gets a signed
    # ID (R1+/R1-, or A1++/A1+/A1-/A1--) so no line is left unlabelled.
    contrasts_of = {}                   # group -> contrasts drawn, in data order
    positive_of = {}                    # (group, contrast) -> is it a positive one
    for (grp, contrast), g in df.groupby([group_col, intensity_col], sort=False):
        contrasts_of.setdefault(grp, []).append(contrast)
        positive_of[(grp, contrast)] = bool(g["_is_positive"].iloc[0])
    line_id_of = {}                     # (group, contrast) -> ID shown on the line
    for grp, contrasts in contrasts_of.items():
        base = id_of.get(grp)
        if not base:
            continue
        signed = len(contrasts) > 1
        for contrast in contrasts:
            line_id_of[(grp, contrast)] = (
                base + contrast_suffix(contrast) if signed else base
            )

    # --- figure / axes grid ----------------------------------------------
    n = len(subplot_order)
    ncols = ncols or n
    nrows = int(np.ceil(n / ncols))
    fig, axarr = plt.subplots(
        nrows, ncols, figsize=figsize, sharey=sharey, squeeze=False
    )
    flat_axes = axarr.ravel()
    axes_by_subplot = {}

    for i, sp in enumerate(subplot_order):
        ax = flat_axes[i]
        axes_by_subplot[sp] = ax
        sub = df[df[subplot_col] == sp]

        # candidate anchor point for each ID label.
        anchors = {}  # line ID -> (x, y, color, is_sig, rank)

        # one line per (group, intensity)
        for (grp, intensity), g in sub.groupby(
            [group_col, intensity_col], sort=False
        ):
            if sort_x:
                g = g.sort_values(x_col)
            is_positive = bool(g["_is_positive"].iloc[0])
            is_sig = bool(g["_sig"].iloc[0])
            color = color_of.get(grp, "0.5")
            alpha = positive_alpha if is_positive else negative_alpha
            if not is_sig:                       # fade non-significant lines
                alpha *= id_faded_alpha

            # remember an anchor for this line's ID (end or start of line).
            # IDs shared by several lines (a group drawn as one label) prefer a
            # significant line, then a positive one, then the most extreme point
            # -- so the label attaches to the strongest signal it stands for.
            line_id = line_id_of.get((grp, intensity))
            if line_ids and line_id:
                row = g.iloc[-1] if line_id_pos == "end" else g.iloc[0]
                rank = (is_sig, is_positive, abs(row[y_col]))
                prev = anchors.get(line_id)
                if prev is None or rank > prev[4]:
                    anchors[line_id] = (row[x_col], row[y_col], color, is_sig,
                                        rank)

            ax.plot(
                g[x_col], g[y_col],
                color=color, alpha=alpha, linewidth=linewidth,
                linestyle=linestyle_of.get(grp, "-"),
                zorder=(3 if is_positive else 2) - (0 if is_sig else 1.5),
            )
            if show_ci and conf_low_col in g and conf_high_col in g:
                ax.fill_between(
                    g[x_col], g[conf_low_col], g[conf_high_col],
                    color=color,
                    alpha=ci_alpha * (1.0 if is_positive else 0.6)
                    * (1.0 if is_sig else id_faded_alpha),
                    linewidth=0, zorder=1,
                )

        if zero_line:
            ax.axhline(0, color="0.55", linewidth=0.9, zorder=0)
        ax.set_title(_resolve(subplot_titles, sp), fontsize=title_fs,
                     fontweight="bold", pad=10)
        # x label: per-subplot mapping or a single shared string
        if isinstance(x_label, dict):
            ax.set_xlabel(x_label.get(sp, ""), fontsize=xlabel_fs)
        elif x_label is not None:
            ax.set_xlabel(x_label, fontsize=xlabel_fs)
        else:
            ax.set_xlabel(_resolve(subplot_titles, sp), fontsize=xlabel_fs)
        ax.tick_params(labelsize=13 * font_scale)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        if line_ids and anchors:
            _annotate_line_ids(ax, anchors, line_id_pos, id_fs, id_faded_alpha)

    # only the first column gets the y label
    for r in range(nrows):
        axarr[r, 0].set_ylabel(y_label, fontsize=ylabel_fs)
    # hide any unused axes
    for j in range(n, len(flat_axes)):
        flat_axes[j].set_visible(False)

    # --- legend: vertical on the right (default) or horizontal on top -----
    if legend_loc not in ("right", "top"):
        raise ValueError("legend_loc must be 'right' or 'top'")
    horizontal = legend_loc == "top"

    # everything the legend needs to spell out the contrasts of a group that is
    # drawn as more than one line (see `line_id_of` above).
    line_legend = dict(
        contrasts_of=contrasts_of, line_id_of=line_id_of,
        positive_of=positive_of, intensity_labels=intensity_labels,
        positive_alpha=positive_alpha, negative_alpha=negative_alpha,
    )

    legend_ncol = 1
    if supergroups is not None:
        if horizontal:
            # one column per supergroup, laid out side by side across the top
            legend_handles, legend_texts, legend_ncol = (
                _build_supergroup_legend_columns(
                    supergroups, color_of, linestyle_of, group_labels, id_of,
                    line_legend,
                )
            )
        else:
            # bold supergroup header (shared color), one entry per group/linestyle
            legend_handles, legend_texts = _build_supergroup_legend(
                supergroups, color_of, linestyle_of, group_labels, id_of,
                line_legend,
            )
    else:
        # grouped by facet, sub-entries per contrast (positive/negative by alpha)
        legend_handles, legend_texts = _build_grouped_legend(
            df, group_order, group_col, intensity_col, color_of,
            positive_alpha, negative_alpha, group_labels, intensity_labels, values_to_show,
        )

    if horizontal:
        leg = fig.legend(
            legend_handles, legend_texts,
            loc="upper center", bbox_to_anchor=(0.5, 1.0),
            ncol=legend_ncol, columnspacing=2.5,
            frameon=False,
            handlelength=3.2,
            handletextpad=0.8,
            labelspacing=0.5,
            fontsize=legend_fs,
            title=legend_title,
        )
        # Grow the figure so the legend gets its own band above the subplots
        # instead of eating into them: with `values_to_show="all"` each group
        # expands into one row per contrast, so the legend is several times
        # taller than the 4-5 rows of the positive-only figure. Measure the
        # rendered legend rather than guessing from the row count.
        band = _rendered_height_inches(fig, leg) + 0.25
        fig.set_figheight(figsize[1] + band)
        fig.tight_layout(rect=(0, 0, 1, 1 - band / (figsize[1] + band)))
    else:
        leg = fig.legend(
            legend_handles, legend_texts,
            loc="center left", bbox_to_anchor=(0.84, 0.5),
            frameon=False,
            handlelength=3.2,      # longer sample lines -> patterns are visible
            handletextpad=0.8,
            labelspacing=0.85,     # more vertical breathing room
            fontsize=legend_fs,
            title=legend_title,
        )
        # a legend taller than the figure would be clipped: grow the figure to
        # fit it (same reason as the horizontal case above).
        needed = _rendered_height_inches(fig, leg) + 0.25
        if needed > figsize[1]:
            fig.set_figheight(needed)
        fig.tight_layout(rect=(0, 0, 0.83, 1))
    return fig, axes_by_subplot


# Default line styles cycled to tell apart groups inside one color/supergroup.
_DEFAULT_LINESTYLES = ["-", "--", ":", "-."]


def _build_group_ids(group_ids, supergroups, supergroup_id_prefix, group_order):
    """Return {group_value: short id}. Explicit `group_ids` win; otherwise IDs
    are auto-built from supergroups as <prefix><n> (e.g. R1, R2, G1)."""
    if group_ids:
        return dict(group_ids)
    id_of = {}
    if supergroups:
        prefix_map = supergroup_id_prefix or {}
        for sg, groups in supergroups.items():
            prefix = prefix_map.get(sg) or next(
                (c for c in str(sg) if c.isalnum()), "X").upper()
            for n, grp in enumerate(groups, start=1):
                id_of[grp] = f"{prefix}{n}"
    return id_of


def _annotate_line_ids(ax, anchors, pos, fontsize, faded_alpha=0.4):
    """Place each line's ID at the start/end of its line, spreading labels
    vertically so they don't overlap and drawing a thin connector line.

    Lines whose anchor is not significant get a dimmed label/connector at
    ``faded_alpha``; significant ones stay fully opaque.
    """
    items = [(line_id, x, y, c, 1.0 if is_sig else faded_alpha)
             for line_id, (x, y, c, is_sig, _rank) in anchors.items()]
    if not items:
        return
    items.sort(key=lambda t: t[2])  # by y

    y0, y1 = ax.get_ylim()
    x0, x1 = ax.get_xlim()
    # 5% of the axis per label, but never more than fits: with every contrast
    # drawn there can be ~20 labels on one panel, and a fixed gap would push the
    # whole stack off the top.
    min_gap = (y1 - y0) * min(0.05, 0.95 / max(len(items), 1))
    # push labels apart upward, then shift the block back into range
    disp = [items[0][2]]
    for _, _, y, _, _ in items[1:]:
        disp.append(max(y, disp[-1] + min_gap))
    overflow = disp[-1] - y1
    if overflow > 0:
        disp = [d - overflow for d in disp]

    sign = 1 if pos == "end" else -1
    x_text = (x1 if pos == "end" else x0) + sign * (x1 - x0) * 0.03
    ha = "left" if pos == "end" else "right"
    for (gid, x, y, color, alpha), y_disp in zip(items, disp):
        ax.annotate(
            gid, xy=(x, y), xytext=(x_text, y_disp),
            color=color, fontsize=fontsize, fontweight="bold", alpha=alpha,
            va="center", ha=ha, annotation_clip=False,
            arrowprops=dict(arrowstyle="-", color=color,
                            lw=0.7, alpha=0.7 * alpha,
                            shrinkA=0, shrinkB=2),
        )


def _derive_supergroup_styles(supergroups, supergroup_colors, linestyles,
                              group_order):
    """From {supergroup: [group, ...]} build per-group color and line style.

    All groups in a supergroup share the supergroup's color; within it they
    cycle through line styles (unless an explicit `linestyles` overrides them).
    Returns (color_of, linestyle_of, ordered_group_list).
    """
    color_cycle = itertools.cycle(_DEFAULT_PALETTE)
    color_of, linestyle_of, ordered = {}, dict(linestyles or {}), []
    for sg, groups in supergroups.items():
        if supergroup_colors and sg in supergroup_colors:
            sg_color = supergroup_colors[sg]
        else:
            sg_color = next(color_cycle)
        ls_cycle = itertools.cycle(_DEFAULT_LINESTYLES)
        for grp in groups:
            color_of[grp] = sg_color
            linestyle_of.setdefault(grp, next(ls_cycle))
            ordered.append(grp)
    # keep any groups not mentioned in supergroups (drawn in grey, solid)
    for grp in group_order:
        if grp not in color_of:
            color_of[grp] = "0.5"
            ordered.append(grp)
    return color_of, linestyle_of, ordered


def _rendered_height_inches(fig, artist):
    """Height an already-created artist (here: a legend) occupies, in inches.

    Requires a draw so the text has been laid out; falls back to 0 on backends
    that cannot measure it.
    """
    try:
        fig.canvas.draw()
        return artist.get_window_extent().height / fig.dpi
    except Exception:
        return 0.0


def _group_legend_rows(grp, color_of, linestyle_of, group_labels, id_of,
                       line_legend, indent="   "):
    """(handle, text) rows describing one group in a supergroup legend.

    A group drawn as a single line stays a one-liner (``R1: Broker advantages``).
    A group drawn as several lines -- always the case for
    ``values_to_show="all"`` -- becomes its name followed by one row per
    contrast, each carrying the signed ID actually printed on the line::

        Broker advantages
          R1+: Referred by someone trusted
          R1-: Not referred by someone trusted
    """
    blank = Line2D([], [], linestyle="none")
    color = color_of.get(grp, "0.5")
    linestyle = linestyle_of.get(grp, "-")
    label = str(_resolve(group_labels, grp))
    contrasts = (line_legend or {}).get("contrasts_of", {}).get(grp, [])

    if len(contrasts) <= 1:
        handle = Line2D([], [], color=color, linestyle=linestyle, linewidth=2.5)
        gid = id_of.get(grp)
        return [(handle, f"{indent}{gid}: {label}" if gid
                 else f"{indent}{label}")]

    rows = [(blank, f"{indent}{label}")]
    for contrast in contrasts:
        is_positive = line_legend["positive_of"].get((grp, contrast), True)
        rows.append((
            Line2D(
                [], [], color=color, linestyle=linestyle, linewidth=2.5,
                alpha=(line_legend["positive_alpha"] if is_positive
                       else line_legend["negative_alpha"]),
            ),
            "{}  {}: {}".format(
                indent,
                line_legend["line_id_of"].get((grp, contrast), ""),
                _resolve(line_legend["intensity_labels"], contrast),
            ),
        ))
    return rows


def _build_supergroup_legend(supergroups, color_of, linestyle_of, group_labels,
                             id_of=None, line_legend=None):
    """Bold supergroup header (its shared color) then one line per group,
    distinguished by line style and prefixed with its ID. Groups drawn as
    several lines are expanded into one row per contrast."""
    id_of = id_of or {}
    handles, texts = [], []
    blank = Line2D([], [], linestyle="none")
    for i, (sg, groups) in enumerate(supergroups.items()):
        if i > 0:  # blank spacer row between super-groups
            handles.append(blank)
            texts.append("")
        handles.append(blank)
        texts.append(r"$\bf{" + str(sg).replace(" ", r"\ ") + "}$")
        for grp in groups:
            for handle, text in _group_legend_rows(
                grp, color_of, linestyle_of, group_labels, id_of, line_legend,
            ):
                handles.append(handle)
                texts.append(text)
    return handles, texts


def _build_supergroup_legend_columns(supergroups, color_of, linestyle_of,
                                     group_labels, id_of=None,
                                     line_legend=None):
    """Like `_build_supergroup_legend`, but arranged so each supergroup becomes
    its own column of a horizontal (top-of-figure) legend.

    `matplotlib` fills a multi-column legend column by column, so to get one
    supergroup per column we build each column (bold header + its group rows),
    pad them all to equal height with invisible blanks, then concatenate them.
    Returns (handles, texts, ncol) where ncol == number of columns.
    """
    id_of = id_of or {}
    blank = Line2D([], [], linestyle="none")

    columns = []  # each is a list of (handle, text) for one supergroup
    for sg, groups in supergroups.items():
        col = [(blank, r"$\bf{" + str(sg).replace(" ", r"\ ") + "}$")]
        for grp in groups:
            col.extend(_group_legend_rows(
                grp, color_of, linestyle_of, group_labels, id_of, line_legend,
                indent="",
            ))
        columns.append(col)

    nrows = max(len(col) for col in columns)
    for col in columns:                       # pad short columns with blanks
        col.extend([(blank, "")] * (nrows - len(col)))

    handles, texts = [], []
    for col in columns:                       # concatenate -> column-major fill
        for handle, text in col:
            handles.append(handle)
            texts.append(text)
    return handles, texts, len(columns)


def _build_grouped_legend(
    df, group_order, group_col, intensity_col, color_of,
    positive_alpha, negative_alpha, group_labels, intensity_labels, values_to_show,
):
    """Build (handles, labels) where each facet is a bold header followed by
    its contrast lines. Header rows use an invisible proxy handle."""
    handles, texts = [], []
    blank = Line2D([], [], linestyle="none")

    for grp in group_order:
        g = df[df[group_col] == grp]
        if g.empty:
            continue
        # header
        handles.append(blank)
        texts.append(r"$\bf{" + str(_resolve(group_labels, grp)).replace(
            " ", r"\ ") + "}$")
        # contrasts within this facet, positive first then negative
        seen = list(dict.fromkeys(zip(g[intensity_col], g["_is_positive"])))
        seen.sort(key=lambda t: (not t[1]))  # positive (True) first
        for intensity, is_positive in seen:
            if values_to_show == "positive" and not is_positive:
                continue
            if values_to_show == "negative" and is_positive:
                continue
            handles.append(Line2D(
                [], [], color=color_of.get(grp, "0.5"),
                alpha=positive_alpha if is_positive else negative_alpha, linewidth=2.5,
            ))
            texts.append("   " + str(_resolve(intensity_labels, intensity)))
    return handles, texts


# ---------------------------------------------------------------------------
# Demo / convenience loader for this project's three cultural-index tables.
# ---------------------------------------------------------------------------
def load_combined(tables_dir=None):
    """Stack the three *_plot.csv tables into one tidy frame with the column
    names `plot_ame` expects (index_name, cultural_index, conf_low, conf_high).
    """
    import pandas as pd
    from pathlib import Path

    if tables_dir is None:
        raise ValueError("tables_dir cannot be empty")
    
    tables_dir = Path(tables_dir)
    spec = {
        "uni_plot.csv": ("Universalism", "universalism_index"),
        "col_plot.csv": ("Collectivism", "hofstede_collectivism"),
        "pdi_plot.csv": ("Power distance", "hofstede_pdi"),
    }
    frames = []
    for fname, (index_name, xcol) in spec.items():
        d = pd.read_csv(tables_dir / fname)
        d = d.rename(columns={
            xcol: "cultural_index",
            "conf.low": "conf_low",
            "conf.high": "conf_high",
        })
        d["index_name"] = index_name
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


# Per cultural index: (display name, x column in the *_v2.csv, file prefix used
# by both the *_v2.csv predictions and the *_pvalue.csv significance tables).
_PRED_SPEC = {
    "uni": ("Universalism", "universalism_index"),
    "col": ("Collectivism", "collectivism_index"),
    "pdi": ("Power distance", "powerdistance_index"),
    "wvs": ("Traditionalism", "wvs_traditional_vs_secular_z"),
}


def _parse_pvalue(value):
    """Parse the `p` column of a *_pvalue.csv (e.g. "0.035" or "< .001").

    Threshold strings like "< .001" are returned as the (already significant)
    upper bound; anything unparseable becomes NaN.
    """
    s = str(value).strip().lower()
    s = s.lstrip("<>=").strip()
    try:
        return float(s)
    except ValueError:
        return float("nan")


def load_combined_pred(tables_dir, alpha=0.05):
    """Stack the three *_v2.csv prediction tables into one tidy frame, adding a
    boolean ``_significant`` column from the matching *_pvalue.csv (p < ``alpha``,
    matched on the contrast label). All contrasts are kept; the caller decides
    how to render the non-significant ones. Output columns match what `plot_ame`
    expects (index_name, cultural_index, conf_low, conf_high, facet_label,
    contrast_label).
    """
    import pandas as pd
    from pathlib import Path

    if tables_dir is None:
        raise ValueError("tables_dir cannot be empty")

    tables_dir = Path(tables_dir)
    frames = []
    for prefix, (index_name, xcol) in _PRED_SPEC.items():
        # only load metrics whose prediction table is present -- so the plot
        # gracefully falls back to 3 columns when e.g. the WVS files are absent.
        if not (tables_dir / f"{prefix}_v5.csv").exists():
            continue
        pred = pd.read_csv(tables_dir / f"{prefix}_v5.csv")
        # fail loudly on a mismatched x column: without this the rename is a
        # silent no-op, `cultural_index` ends up all-NaN after the concat, and
        # the panel renders empty with no error.
        if xcol not in pred.columns:
            raise KeyError(
                f"{prefix}_v5.csv has no x column {xcol!r}; "
                f"available: {list(pred.columns)}"
            )
        pred = pred.rename(columns={
            xcol: "cultural_index",
            "conf.low": "conf_low",
            "conf.high": "conf_high",
        })
        pred["index_name"] = index_name

        # significant contrasts for this index, matched on the contrast label
        pval = pd.read_csv(tables_dir / f"{prefix}_pvalue.csv")
        pval["_p"] = pval["p"].map(_parse_pvalue)
        significant = set(pval.loc[pval["_p"] < alpha, "Contrast"])
        pred["_significant"] = pred["contrast_label"].isin(significant)

        frames.append(pred)
    return pd.concat(frames, ignore_index=True)


# Legend renames (data facet key -> label). `_GROUP_LABELS_LEVEL` additionally
# names the contrast each line represents: with values_to_show="positive" only
# the top-intensity level of every signal is drawn, which is not otherwise visible
# anywhere on the figure (it explains, e.g., why guilt-by-association and
# seniority sit low -- those are the "signal present" levels, and both reduce
# the probability of selection).
_GROUP_LABELS = {
    "Cumulative advantage": "Rich-get-richer",
    "Guilt by association": "Guilt-by-association",
}
_GROUP_LABELS_LEVEL = {
    "Broker advantages": "Broker advantages (referred)",
    "Chaperone effects": "Chaperone effects (prestigious co-author)",
    "Guilt by association": "Guilt-by-association (unethical co-author)",
    "Gender homophily": "Gender homophily (same gender)",
    "Location homophily": "Location homophily (same country)",
    "Cumulative advantage": "Rich-get-richer (much more citations)",
    "Institutional prestige": "Institutional prestige (top-ranked)",
    "Seniority": "Seniority (much more experience)",
}


def run(tables_dir, fn_out, plot_type="ame", font_scale=1.0, bipolar=False,
        level_labels=False, values_to_show="positive"):
    if plot_type == "pred":
        df = load_combined_pred(tables_dir)
    else:
        df = load_combined(tables_dir)

    # Once more than one contrast per signal is drawn, the legend already names
    # every contrast (one row per line, with its signed ID), so the "(referred)"
    # style level suffix on the group name would be both redundant and wrong --
    # it names only the positive level.
    if values_to_show != "positive":
        level_labels = False

    # 4 metrics (e.g. + Traditionalism) -> 4 columns with a horizontal legend on
    # top; 3 metrics keep the original 3-column layout with the legend on the
    # right.
    n_subplots = df["index_name"].nunique()
    wide = n_subplots >= 4
    legend_loc = "top" if wide else "right"
    figsize = (20, 7.5) if wide else (16, 6)

    # x-axis labels. Default: the raw index name. When ``bipolar`` is on, show
    # both poles of each dimension with an arrow pointing toward higher values
    # (x increases left to right), so the reader can read direction directly.
    if bipolar:
        x_label = {
            "Universalism": r"particularistic $\rightarrow$ universalistic",
            "Collectivism": r"individualistic $\rightarrow$ collectivistic",
            "Power distance": r"low $\rightarrow$ high power distance",
            "Traditionalism": r"traditional $\rightarrow$ secular",
        }
    else:
        x_label = {
            "Universalism": "Universalism index",
            "Collectivism": "Hofstede collectivism",
            "Power distance": "Hofstede power-distance",
            "Traditionalism": "WVS Traditional Values",
        }

    fig, _ = plot_ame(
        df,
        subplot_col="index_name",
        x_col="cultural_index",
        y_col="estimate",
        conf_low_col="conf_low",
        conf_high_col="conf_high",
        group_col="facet_label",
        intensity_col="contrast_label",
        values_to_show=values_to_show,
        significance_col="_significant" if plot_type == "pred" else None,
        subplot_titles={                        # rename per subplot
            "Universalism": "a) Universalism",
            "Collectivism": "b) Collectivism",
            "Power distance": "c) Power distance",
            "Traditionalism": "d) Traditionalism",
        },
        x_label=x_label,                 # per-subplot (see bipolar toggle above)
        # 3 main groups; order of each list sets the line order, IDs and styles
        supergroups={
            "Relational signals": [
                "Broker advantages", "Chaperone effects", "Guilt by association",
            ],
            "In-group signals": [
                "Gender homophily", "Location homophily",
            ],
            "Achievement signals": [
                "Cumulative advantage", "Institutional prestige", "Seniority",
            ],
        },
        supergroup_colors={               # one shared color per main group
            "Relational signals": "#1267B3",   # blue
            "In-group signals": "#E51A2D",     # red
            "Achievement signals": "#16A03A",  # green
        },
        supergroup_id_prefix={            # ID letters: R1.. G1.. A1..
            "Relational signals": "R",
            "In-group signals": "G",
            "Achievement signals": "A",
        },
        group_labels=_GROUP_LABELS_LEVEL if level_labels else _GROUP_LABELS,
        line_ids=True,                    # draw IDs on the lines
        line_id_pos="end",                # at the end of each line
        # predictions are probabilities, not effects: label accordingly and
        # drop the y=0 reference line (it would squash the axis).
        y_label="Predicted probability" if plot_type == "pred" else "AME",
        zero_line=plot_type != "pred",
        figsize=figsize,
        legend_loc=legend_loc,
        font_scale=font_scale,
    )
    fig.savefig(fn_out, dpi=600, bbox_inches="tight")
    print("saved", fn_out)

if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--type", dest="plot_type", choices=("ame", "pred"), default="ame",
        help="ame: read *_plot.csv marginal effects (default). "
             "pred: read *_v5.csv predictions filtered by *_pvalue.csv.",
    )
    parser.add_argument(
        "--tables-dir",
        default="/code/espinl/PerceptionNetworkFairness/results/tables",
    )
    parser.add_argument("--out", default=None, help="output figure path")
    parser.add_argument(
        "--font-scale", type=float, default=1.0,
        help="multiply every font size (titles, axis labels, ticks, legend, "
             "line IDs) by this factor. e.g. 1.3 makes everything 30%% larger.",
    )
    parser.add_argument(
        "--bipolar", action="store_true",
        help="label each x-axis with both poles of the dimension "
             "(e.g. 'Particularism -> Universalism') instead of the raw index "
             "name. Off by default (labels shown as-is).",
    )
    parser.add_argument(
        "--level-labels", action="store_true",
        help="append the plotted contrast to each legend entry, e.g. "
             "'R3: Guilt-by-association (unethical co-author)'. Makes explicit "
             "that only the top-intensity level of each signal is drawn. Off "
             "by default (legend shows the mechanism name alone).",
    )
    parser.add_argument(
        "--values-to-show", choices=("all", "positive", "negative"),
        default="positive",
        help="which contrasts to draw. positive (default): only the contrasts "
             "where the signal is present/stronger (e.g. 'Much more "
             "citations', 'Lives in same country'). negative: only their "
             "counterparts (e.g. 'Does not live in same country'). all: both, "
             "with the negative ones faded.",
    )
    args = parser.parse_args()

    sns.set_context('paper', 1.5)

    version = 10
    default_out = {
        "ame": f"results/ame/ame_supergroups_RQ2-5_v{version}.pdf",
        "pred": f"results/ame/pred_supergroups_RQ2-5_v{version}.pdf",
    }[args.plot_type]
    root = Path("/code/espinl/PerceptionNetworkFairness")
    fn_out = Path(args.out) if args.out else root / default_out

    run(args.tables_dir, fn_out, plot_type=args.plot_type,
        font_scale=args.font_scale, bipolar=args.bipolar,
        level_labels=args.level_labels,
        values_to_show=args.values_to_show)
