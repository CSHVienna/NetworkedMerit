"""Reusable plotting for conditional Average Marginal Effects (AME).

`plot_ame` draws one subplot per `subplot_col` value (e.g. each cultural
`index_name`). Within each subplot it plots one line per
(group, intensity) combination: the *group* (`facet_label`) sets the color,
the *intensity* (`contrast_label`) sets the shade -- "positive" contrasts
(much more / worked / same / graduated / lives / referred) are drawn opaque,
"negative" ones (not / does not / different) faded -- and, with
`linestyle_by="contrast"`, also the line style: solid "+", dashed "++",
dotted "-", dash-dot "--". A 95% CI band is shaded between
`conf_low_col`/`conf_high_col`.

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
import matplotlib.transforms as mtransforms
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize, TwoSlopeNorm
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


# Line style per sign suffix, used when `linestyle_by="contrast"`: the style
# encodes *how much* of the signal is present, so a reader can tell "+" from
# "++" without looking up the ID.
# _SUFFIX_LINESTYLES = {
#     "+":  "-",                          # solid
#     "++": (0, (6, 2)),                  # dashed
#     "-":  (0, (1, 1.8)),                # dotted
#     "--": (0, (5, 1.6, 1, 1.6)),        # dash-dot
# }
_SUFFIX_LINESTYLES = {
    "+":  "-",                          # solid
    "++": "-",                          # solid
    "-":  "--",                         # dashed
    "--": "--"                          # dashed
}

# Diverging scale used for the cultural dimensions in the country maps
# (2_country_indices_maps.ipynb): low pole (particularistic / individualistic /
# egalitarian / secular) -> neutral at z=0 -> high pole (universalistic /
# collectivistic / hierarchical / traditional).
_CULTURE_COLORS = ("#9D7116", "#E6CF8F", "#E8E7E2", "#C5B7D8", "#523381")

def _resolve(mapping, key):
    """Look a key up in an optional rename mapping, falling back to the key."""
    if mapping is None:
        return key
    return mapping.get(key, key)


def _draw_x_reference(ax, ref, fontsize, color="0.35"):
    """Shade the x range [ref["low"], ref["high"]] and draw vertical lines at
    low (dashed), mean (solid) and high (dashed), labelled "-1 SD", "M",
    "+1 SD" just inside the top of the axes.

    The x limits are kept as they are: a point outside them (an extrapolation,
    e.g. collectivism's -1 SD) is not drawn; its label is pinned to that edge
    with an arrow pointing outwards and its value spelled out.
    """
    x0, x1 = ax.get_xlim()
    trans = mtransforms.blended_transform_factory(ax.transData, ax.transAxes)
    ax.axvspan(max(ref["low"], x0), min(ref["high"], x1),
               color=color, alpha=0.08, linewidth=0, zorder=0)
    for key, text, ls in (("low", r"$-1$ SD", (0, (4, 3))),
                          ("mean", r"$M$", "-"),
                          ("high", r"$+1$ SD", (0, (4, 3)))):
        x = ref[key]
        if x0 <= x <= x1:
            ax.axvline(x, color=color, linewidth=1.0, linestyle=ls, zorder=0)
            ax.text(x, 0.99, text, transform=trans, ha="center", va="top",
                    fontsize=fontsize, color=color,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.0))
        else:                     # outside the plotted range: pin to the edge,
            left = x < x0         # one line lower so it can't hide the M label
            ax.text(x0 if left else x1, 0.94,
                    (rf"$\leftarrow$ {text} (${x:.2f}$)" if left
                     else rf"{text} (${x:.2f}$) $\rightarrow$"),
                    transform=trans, ha="left" if left else "right",
                    va="top", fontsize=fontsize, color=color,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.0))
    ax.set_xlim(x0, x1)


def _draw_x_reference_brackets(ax, ref, fontsize, color="0.35",
                               y_top=0.955, y_bottom=0.045, tick=0.03):
    """Lighter alternative to `_draw_x_reference`: two horizontal brackets
    spanning [ref["low"], ref["high"]] -- one near the top of the axes with
    its end ticks pointing down, one near the bottom pointing up -- so the
    curves sit between them. A short tick on each bracket marks the mean.
    Labels "-1 SD", "M", "+1 SD" sit just above the top bracket.

    An end outside the x limits (e.g. collectivism's -1 SD) is clipped at the
    edge with an outward arrowhead instead of an end tick, and its value is
    spelled out below the top bracket.
    """
    x0, x1 = ax.get_xlim()
    trans = mtransforms.blended_transform_factory(ax.transData, ax.transAxes)
    lo, m, hi = ref["low"], ref["mean"], ref["high"]
    a, b = max(lo, x0), min(hi, x1)
    style = dict(color=color, linewidth=1.2, transform=trans, clip_on=False,
                 zorder=4, solid_capstyle="butt")
    for y, d in ((y_top, -tick), (y_bottom, tick)):   # d: tick direction
        ax.plot([a, b], [y, y], **style)
        if x0 <= m <= x1:                              # mean: half-length tick
            ax.plot([m, m], [y, y + d / 2], **style)
        for x, edge, marker in ((lo, a, "<"), (hi, b, ">")):
            if x0 <= x <= x1:
                ax.plot([x, x], [y, y + d], **style)
            else:
                ax.plot([edge], [y], marker=marker, markersize=5,
                        color=color, transform=trans, clip_on=False, zorder=4)

    for key, text in (("low", r"$-1$ SD"), ("mean", r"$M$"),
                      ("high", r"$+1$ SD")):
        x = ref[key]
        if x0 <= x <= x1:
            ax.text(x, y_top + 0.008, text, transform=trans, ha="center",
                    va="bottom", fontsize=fontsize, color=color)
        else:
            left = x < x0
            ax.text(x0 if left else x1, y_top - tick - 0.01,
                    rf"{text} (${x:.2f}$)", transform=trans,
                    ha="left" if left else "right", va="top",
                    fontsize=fontsize, color=color, zorder=5,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.0,
                              alpha=0.7))   # curves stay visible behind it
    ax.set_xlim(x0, x1)


def _strip_offset_pts(ax, height_pts, gap_pts):
    """Distance (points) from the x-axis down to the centre of the culture
    strip, exactly as `_draw_culture_strip` places it."""
    ticks = ax.xaxis.get_major_ticks()
    tick_len = ticks[0].tick1line.get_markersize() if ticks else 3.5
    return tick_len + gap_pts + height_pts / 2


def _draw_x_reference_strip(ax, ref, height_pts=6.0, gap_pts=1.5,
                            color="0.1", linewidth=2.0, overhang_pts=2.5,
                            arm_pts=3.5):
    """Third style for the respondent mean +- 1 SD: drawn on the culture
    strip only, so the plotting area stays clean. A square bracket "[" at
    ref["low"] and "]" at ref["high"], each a bit taller than the strip
    (`overhang_pts` above and below) with short arms (`arm_pts`) pointing
    inwards, and a thin tick through the strip at ref["mean"].

    An end outside the x limits (e.g. collectivism's -1 SD) gets an outward
    arrowhead at the edge instead of a bracket. Call after
    `_draw_culture_strip` with the same `height_pts` / `gap_pts`.
    """
    from matplotlib.path import Path as MPath

    fig = ax.figure
    x0, x1 = ax.get_xlim()
    centre = _strip_offset_pts(ax, height_pts, gap_pts)
    # x in data, y on the strip centre (fixed points below the axis)
    on_strip = (mtransforms.blended_transform_factory(ax.transData,
                                                      ax.transAxes)
                + mtransforms.ScaledTranslation(0, -centre / 72,
                                                fig.dpi_scale_trans))
    half = height_pts / 2 + overhang_pts

    def shape(verts, size_pts, lw):
        # a custom marker is drawn in points around its data position;
        # matplotlib scales the path so its largest |coordinate| maps to
        # markersize / 2, hence the path is given in points and
        # markersize = 2 * max |coordinate|
        return dict(marker=MPath(verts), markersize=2 * size_pts,
                    markerfacecolor="none", markeredgecolor=color,
                    markeredgewidth=lw, linestyle="none",
                    transform=on_strip, clip_on=False, zorder=5)

    lo, m, hi = ref["low"], ref["mean"], ref["high"]
    for x, d, marker, edge in ((lo, 1, "<", x0), (hi, -1, ">", x1)):
        if x0 <= x <= x1:       # d = +1: "[" (arms right), -1: "]"
            verts = [(d * arm_pts, half), (0, half), (0, -half),
                     (d * arm_pts, -half)]
            ax.plot([x], [0], **shape(verts, max(half, arm_pts), linewidth))
        else:                   # outside the axis: outward arrowhead
            ax.plot([edge], [0], marker=marker, markersize=2.8 * linewidth,
                    color=color, transform=on_strip, clip_on=False,
                    zorder=5, linestyle="none")
    if x0 <= m <= x1:           # mean: thin tick through the strip
        hs = height_pts / 2
        ax.plot([m], [0], **shape([(0, hs), (0, -hs)], hs, 0.6 * linewidth))
    # the brackets stick out below the strip: give the tick labels room
    ax.tick_params(axis="x",
                   pad=plt.rcParams["xtick.major.pad"] + 2 * gap_pts
                   + height_pts + overhang_pts + linewidth)
    ax.set_xlim(x0, x1)


def _draw_x_reference_box(ax, ref, height_pts=6.0, gap_pts=1.5,
                          color="0.15", linewidth=1.2, pad_pts=0.6):
    """Fourth style for the respondent mean +- 1 SD, also only on the
    culture strip: a rectangle outlines the part of the strip from
    ref["low"] to ref["high"], and a small notch (a downward triangle on the
    top edge) marks ref["mean"].

    An end outside the x limits (e.g. collectivism's -1 SD) leaves the box
    open on that side, with an outward arrowhead at the edge. Call after
    `_draw_culture_strip` with the same `height_pts` / `gap_pts`.
    """
    fig = ax.figure
    x0, x1 = ax.get_xlim()
    centre = _strip_offset_pts(ax, height_pts, gap_pts)
    half = height_pts / 2 + pad_pts

    def at(pts_below_axis):     # x in data, y = fixed points below the axis
        return (mtransforms.blended_transform_factory(ax.transData,
                                                      ax.transAxes)
                + mtransforms.ScaledTranslation(0, -pts_below_axis / 72,
                                                fig.dpi_scale_trans))

    top, mid, bot = at(centre - half), at(centre), at(centre + half)
    lo, m, hi = ref["low"], ref["mean"], ref["high"]
    a, b = max(lo, x0), min(hi, x1)
    style = dict(color=color, linewidth=linewidth, clip_on=False, zorder=5,
                 solid_capstyle="projecting")
    for tr in (top, bot):
        ax.plot([a, b], [0, 0], transform=tr, **style)
    for x, edge, marker in ((lo, a, "<"), (hi, b, ">")):
        if x0 <= x <= x1:       # closed end: vertical edge of the box (its
            # ends live in different transforms: draw as an annotation)
            ax.annotate("", xy=(x, 0), xycoords=bot, xytext=(x, 0),
                        textcoords=top,
                        arrowprops=dict(arrowstyle="-", color=color,
                                        linewidth=linewidth,
                                        shrinkA=0, shrinkB=0),
                        annotation_clip=False, zorder=5)
        else:                   # open end: arrowhead pointing outwards
            ax.plot([edge], [0], marker=marker, markersize=4.5, color=color,
                    transform=mid, clip_on=False, zorder=5)
    if x0 <= m <= x1:
        ax.plot([m], [0], marker="v", markersize=4.5, color=color,
                transform=top, clip_on=False, zorder=6,
                markeredgewidth=0)
    # the box sticks out a little below the strip: give the tick labels room
    ax.tick_params(axis="x",
                   pad=plt.rcParams["xtick.major.pad"] + 2 * gap_pts
                   + height_pts + 2 * pad_pts + linewidth)
    ax.set_xlim(x0, x1)


def respondent_sd_range(country_file, index_cols=None):
    """Respondent-weighted mean +- 1 SD of each cultural index, as used for the
    Low / Mean / High columns of the SI predicted-probability tables.

    Each country in ``country_file`` (fig3_country_indices.csv) is weighted by
    its ``n_respondents``; countries without a value are dropped. Returns
    ``{index_name: {"low", "mean", "high"}}`` keyed like ``_PANELS`` values.
    """
    import pandas as pd

    if index_cols is None:
        index_cols = {
            "Universalism": "universalism_index",
            "Collectivism": "collectivism_index",
            "Power distance": "powerdistance_index",
            "Traditionalism": "traditionalism_index",
        }
    countries = pd.read_csv(country_file)
    out = {}
    for name, col in index_cols.items():
        d = countries.dropna(subset=[col])
        x = d[col].to_numpy(float)
        w = d["n_respondents"].to_numpy(float)
        m = np.average(x, weights=w)
        sd = np.sqrt(np.sum(w * (x - m) ** 2) / (w.sum() - 1))
        out[name] = {"low": m - sd, "mean": m, "high": m + sd}
    return out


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
    linestyle_by="group",       # "group": one style per group (auto-cycled
                                # within a supergroup). "contrast": the style
                                # encodes the sign of the contrast instead --
                                # solid "+", dashed "++", dotted "-",
                                # dash-dot "--" -- shared by every group
    contrast_linestyles=None,   # {sign suffix: linestyle} overriding the
                                # defaults used by linestyle_by="contrast"
    # short IDs (e.g. R1, G2, A3) shown in the legend and on the lines
    group_ids=None,             # {group_value: id}; auto-built from supergroups
    supergroup_id_prefix=None,  # {supergroup_label: letter} for auto IDs
    line_ids=False,             # annotate each line with its ID on the plot
    line_id_pos="end",          # "end" | "start"
    id_fontsize=12.5,
    positive_alpha=1.0,
    negative_alpha=0.8,
    alpha_by="group",        # "contrast": opacity says positive/negative
                                # (`positive_alpha`/`negative_alpha`).
                                # "group": opacity says *which* group inside a
                                # supergroup -- the 1st is fully opaque, each
                                # next one `group_alpha_step` fainter (R1/G1/A1
                                # 1.0, *2 0.8, *3 0.6), so same-colored groups
                                # are told apart without a second color
    group_alpha_step=None,      # fixed opacity drop per position inside a
                                # supergroup when alpha_by="group". None (the
                                # default) spreads 1.0 -> `group_alpha_min`
                                # over however many groups the supergroup has
    group_alpha_min=0.4,        # opacity of the last group of a supergroup
    group_alphas=None,          # {group_value: alpha} overriding the ramp
    nonsignificant_alpha=0.2,   # opacity of everything belonging to a
                                # non-significant line: the line, its CI band
                                # and its ID label. 0 hides them entirely.
                                # Absolute when alpha_by="group" (not a
                                # multiplier), so every faded line sits at the
                                # same opacity
    linewidth=2.0,
    show_ci=True,
    ci_alpha=0.3,
    zero_line=True,             # draw the horizontal reference line at y=0
    random_line=None,           # y value of a dashed "random" reference line
                                # (e.g. 0.5 for a coin flip); None = no line
    culture_colors=None,        # list of colors for a gradient strip under
                                # each x-axis (low pole -> high pole, neutral at
                                # x=0); None = no strip
    culture_strip_height=6.0,   # strip height, in points
    x_reference=None,           # {subplot_value: {"low": .., "mean": ..,
                                # "high": ..}} -> shade [low, high] and draw
                                # vertical lines at low / mean / high (e.g. the
                                # respondent mean +- 1 SD used in the SI
                                # tables); None = nothing drawn
    x_reference_style="shade",  # "shade": shaded band + vertical lines.
                                # "brackets": a bracket at the top (ticks
                                # down) and one at the bottom (ticks up)
                                # "strip": only on the culture strip,
                                # "[" at low, "]" at high, tick at mean.
                                # "box": only on the culture strip, a
                                # rectangle from low to high, notch at mean.
                                # strip / box need culture_colors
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

    # A single resolver used by both the drawing loop and the legend, so the
    # sample lines always match what is on the canvas.
    suffix_styles = dict(_SUFFIX_LINESTYLES)
    suffix_styles.update(contrast_linestyles or {})

    if linestyle_by == "contrast":
        def linestyle_for(grp, contrast):
            return suffix_styles.get(contrast_suffix(contrast), "-")
    elif linestyle_by == "group":
        def linestyle_for(grp, contrast):
            return linestyle_of.get(grp, "-")
    else:
        raise ValueError("linestyle_by must be 'group' or 'contrast'")

    # --- opacity resolver, shared by the drawing loop and the legend --------
    faded_alpha = nonsignificant_alpha
    if alpha_by == "group":
        alpha_of = _derive_group_alphas(supergroups, group_order,
                                        group_alpha_step, group_alpha_min)
        alpha_of.update(group_alphas or {})

        def alpha_for(grp, is_positive):
            return alpha_of.get(grp, 1.0)
    elif alpha_by == "contrast":
        def alpha_for(grp, is_positive):
            return positive_alpha if is_positive else negative_alpha
    else:
        raise ValueError("alpha_by must be 'contrast' or 'group'")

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
                base + _sign_glyph(contrast_suffix(contrast)) if signed
                else base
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
            alpha = alpha_for(grp, is_positive)
            if not is_sig:                       # fade non-significant lines
                # with alpha_by="group" the fade is absolute, so every
                # non-significant line sits at the same opacity regardless of
                # where its group falls in the ramp
                alpha = (faded_alpha if alpha_by == "group"
                         else alpha * faded_alpha)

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
                linestyle=linestyle_for(grp, intensity),
                zorder=(3 if is_positive else 2) - (0 if is_sig else 1.5),
            )
            if show_ci and conf_low_col in g and conf_high_col in g:
                ax.fill_between(
                    g[x_col], g[conf_low_col], g[conf_high_col],
                    color=color,
                    alpha=ci_alpha * alpha,   # band tracks its line's opacity
                    linewidth=0, zorder=1,
                )

        if zero_line:
            ax.axhline(0, color="0.55", linewidth=0.9, zorder=0)
        if random_line is not None:
            ax.axhline(random_line, color="0.35", linewidth=1.1,
                       linestyle=(0, (5, 3)), zorder=0)
        if x_reference and sp in x_reference:
            if x_reference_style in ("strip", "box"):
                pass                # drawn on the culture strip, below
            elif x_reference_style == "brackets":
                _draw_x_reference_brackets(ax, x_reference[sp],
                                           11 * font_scale)
            elif x_reference_style == "shade":
                _draw_x_reference(ax, x_reference[sp], 11 * font_scale)
            else:
                raise ValueError("x_reference_style must be 'shade', "
                                 "'brackets', 'strip' or 'box'")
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
        if culture_colors:
            _draw_culture_strip(ax, culture_colors, culture_strip_height,
                                vmin=sub[x_col].min(), vmax=sub[x_col].max())
        if (x_reference_style in ("strip", "box") and x_reference
                and sp in x_reference):
            if not culture_colors:
                raise ValueError(f"x_reference_style={x_reference_style!r} "
                                 "draws on the culture strip: pass "
                                 "culture_colors (--show-culture-colors)")
            draw = (_draw_x_reference_strip if x_reference_style == "strip"
                    else _draw_x_reference_box)
            draw(ax, x_reference[sp], culture_strip_height)

        if line_ids and anchors:
            # the ID fades with its line, so a hidden line has no label left
            _annotate_line_ids(ax, anchors, line_id_pos, id_fs, faded_alpha)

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
        alpha_for=alpha_for,
    )
    # measured text widths: every alignment in the legend is done with padding
    metrics = _LegendMetrics(fig, legend_fs)

    legend_ncol = 1
    legend_colors = None        # per-row text color (None = leave as-is)
    if supergroups is not None:
        # supergroup letter (R/G/A) shown on its header, taken from the IDs
        supergroup_prefix = _supergroup_prefixes(supergroups, id_of,
                                                 supergroup_id_prefix)
        if horizontal:
            # one column per supergroup, laid out side by side across the top
            legend_handles, legend_texts, legend_colors, legend_ncol = (
                _build_supergroup_legend_columns(
                    supergroups, color_of, linestyle_for, group_labels, id_of,
                    line_legend, supergroup_prefix, metrics,
                )
            )
        else:
            # bold supergroup header (shared color), one entry per group/linestyle
            legend_handles, legend_texts, legend_colors = (
                _build_supergroup_legend(
                    supergroups, color_of, linestyle_for, group_labels, id_of,
                    line_legend, supergroup_prefix, metrics,
                )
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
            handlelength=_LEGEND_HANDLELENGTH,
            handletextpad=_LEGEND_HANDLETEXTPAD,
            labelspacing=0.5,
            fontsize=legend_fs,
            title=legend_title,
        )
        _color_legend_texts(leg, legend_colors)
        _resize_legend_lines(leg, legend_fs)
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
            handlelength=_LEGEND_HANDLELENGTH,
            handletextpad=_LEGEND_HANDLETEXTPAD,
            labelspacing=0.85,     # more vertical breathing room
            fontsize=legend_fs,
            title=legend_title,
        )
        _color_legend_texts(leg, legend_colors)
        _resize_legend_lines(leg, legend_fs)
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


def _draw_culture_strip(ax, colors, height_pts=6.0, gap_pts=1.5, n=400,
                        vmin=None, vmax=None):
    """Gradient strip just below the x-axis showing the dimension's colors.

    Same color rule as the country maps (`libs.visuals.maps._color_mapping`):
    the end colors sit at `vmin`/`vmax` (default: the x-limits; pass the data
    range to match the maps, whose range is the country min/max) and the
    neutral color is pinned to x=0, each side stretched independently. The
    strip spans the full x-limits, so the axis margins beyond the data range
    take the end colors. It is drawn as a thick
    line collection whose y is offset in *points* below the axis, so its size
    does not depend on the final layout; the tick labels are pushed down by
    the same amount to make room for it.
    """
    fig = ax.figure
    x0, x1 = ax.get_xlim()
    cmap = LinearSegmentedColormap.from_list("culture", colors)
    vmin = x0 if vmin is None else vmin
    vmax = x1 if vmax is None else vmax
    norm = (TwoSlopeNorm(vcenter=0, vmin=vmin, vmax=vmax) if vmin < 0 < vmax
            else Normalize(vmin=vmin, vmax=vmax, clip=True))

    # the strip starts below the (outward) tick marks
    ticks = ax.xaxis.get_major_ticks()
    tick_len = ticks[0].tick1line.get_markersize() if ticks else 3.5
    offset = tick_len + gap_pts + height_pts / 2
    trans = (mtransforms.blended_transform_factory(ax.transData, ax.transAxes)
             + mtransforms.ScaledTranslation(0, -offset / 72,
                                             fig.dpi_scale_trans))

    xs = np.linspace(x0, x1, n + 1)
    segments = [[(a, 0), (b, 0)] for a, b in zip(xs[:-1], xs[1:])]
    strip = LineCollection(
        segments, colors=cmap(norm((xs[:-1] + xs[1:]) / 2)),
        linewidths=height_pts, capstyle="butt", transform=trans,
        clip_on=False, zorder=0,
    )
    ax.add_collection(strip, autolim=False)
    ax.set_xlim(x0, x1)                         # keep the strip edge-to-edge
    ax.tick_params(axis="x",
                   pad=plt.rcParams["xtick.major.pad"] + 2 * gap_pts
                   + height_pts)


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


def _derive_group_alphas(supergroups, group_order, step, min_alpha):
    """{group: alpha} ramping down with the group's position in its supergroup.

    The first group of every supergroup is fully opaque and the last one sits at
    `min_alpha`, with the rest spread evenly in between -- so a supergroup of
    three goes 1.0 / 0.7 / 0.4 and one of two goes 1.0 / 0.4 rather than
    1.0 / 0.7. Each supergroup therefore uses the full contrast range no matter
    how many groups it holds, which is what keeps G1 and G2 (same color, same
    line style) apart. An explicit `step` opts out and drops a fixed amount per
    position instead. Groups outside any supergroup stay opaque.
    """
    alpha_of = {}
    for groups in (supergroups or {}).values():
        n = len(groups)
        spread = step if step is not None else (
            (1.0 - min_alpha) / (n - 1) if n > 1 else 0.0)
        for i, grp in enumerate(groups):
            alpha_of[grp] = max(1.0 - spread * i, min_alpha)
    for grp in group_order:
        alpha_of.setdefault(grp, 1.0)
    return alpha_of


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


def _supergroup_prefixes(supergroups, id_of, supergroup_id_prefix=None):
    """{supergroup: ID letter} -- e.g. {"Relational signals": "R"}.

    Explicit `supergroup_id_prefix` wins; otherwise the letter is read back off
    the IDs already assigned to the supergroup's groups (R1 -> "R"), so a custom
    `group_ids` mapping stays consistent with the header.
    """
    prefixes = {}
    for sg, groups in supergroups.items():
        if supergroup_id_prefix and sg in supergroup_id_prefix:
            prefixes[sg] = supergroup_id_prefix[sg]
            continue
        gid = next((id_of.get(g) for g in groups if id_of.get(g)), None)
        prefixes[sg] = "".join(c for c in str(gid) if not c.isdigit()) if gid \
            else None
    return prefixes


def _color_legend_texts(leg, colors):
    """Recolor the header rows of a legend in place, and bold them.

    Colored rows are exactly the structural ones (supergroup headers and group
    names), so color and bold go together. Done after the fact rather than with
    mathtext (``$\\bf{...}$``) because mathtext renders the hyphens in labels
    like "In-group signals" as minus signs.
    """
    if not colors:
        return
    for text, color in zip(leg.get_texts(), colors):
        if color is None:
            continue
        text.set_color(color)
        label = text.get_text()
        if _RULE_CHAR in label:      # the grey rule under a supergroup header
            continue
        text.set_fontweight("bold")
        # the header's two lines ("R" over "Relational signals") are one label,
        # centered against each other
        text.set_multialignment("center")


# The ASCII hyphen is so short next to "+" that it reads as a speck in the
# legend; the typographic minus (U+2212) is drawn at the same width as the
# "+" it is contrasted with.
_SIGN_GLYPH = {"-": "−"}


def _sign_glyph(sign):
    """Display form of a contrast sign ("-" -> a full-width minus)."""
    return "".join(_SIGN_GLYPH.get(ch, ch) for ch in sign)


def _aligned_sign(sign, signs, metrics):
    """Right-align a contrast sign against the widest sign of its group, so the
    colons that follow line up exactly.

    Character counting is not enough here: "+" is more than twice as wide as
    "-" in the text font, so "--" and "++" are not the same width either. The
    padding is therefore measured.
    """
    glyph = _sign_glyph(sign)
    widest = max(metrics.w(_sign_glyph(s)) for s in signs)
    return metrics.pad(widest - metrics.w(glyph)) + glyph


def _group_legend_rows(grp, color_of, linestyle_for, group_labels, id_of,
                       line_legend, indent="   ", metrics=None):
    """(handle, text, color) rows describing one group in a supergroup legend.

    The group name always carries its ID and is printed in the group's color
    (``R1: Broker advantages``). A group drawn as several lines -- always the
    case for ``values_to_show="all"`` -- is followed by one row per contrast,
    each carrying the signed ID actually printed on the line and the line style
    it is drawn with::

        R1: Broker advantages
          R1+: Referred by someone trusted
          R1-: Not referred by someone trusted
    """
    blank = Line2D([], [], linestyle="none")
    color = color_of.get(grp, "0.5")
    label = str(_resolve(group_labels, grp))
    gid = id_of.get(grp)
    named = f"{gid}: {label}" if gid else label
    contrasts = (line_legend or {}).get("contrasts_of", {}).get(grp, [])

    alpha_for = (line_legend or {}).get("alpha_for") or (lambda g, p: 1.0)

    if len(contrasts) <= 1:
        handle = Line2D(
            [], [], color=color, linewidth=2.5,
            linestyle=linestyle_for(grp, contrasts[0]) if contrasts else "-",
            alpha=alpha_for(grp, True),
        )
        # this row carries the line itself, so its text starts past it
        return [(handle, f"{indent}{_line_indent(metrics)}{named}", color)]

    # The group ID is already on the title row, so the contrast rows only carry
    # the sign ("+", "--", ...), indented to start under the title's *text*
    # (past "R1: ") -- which is also where the sample line is redrawn.
    signs = [contrast_suffix(c) for c in contrasts]
    id_width = metrics.wb(f"{gid}: ") if gid else 0.0
    title_indent = metrics.pad(
        max(id_width, (_EM_LINE + _EM_LINE_GAP) * metrics.em))

    rows = [(blank, f"{indent}{named}", color)]
    for contrast, sign in zip(contrasts, signs):
        is_positive = line_legend["positive_of"].get((grp, contrast), True)
        rows.append((
            Line2D(
                [], [], color=color, linewidth=2.5,
                linestyle=linestyle_for(grp, contrast),
                alpha=alpha_for(grp, is_positive),
            ),
            "{}{}{}: {}".format(
                indent, title_indent, _aligned_sign(sign, signs, metrics),
                _resolve(line_legend["intensity_labels"], contrast),
            ),
            None,
        ))
    return rows


# Rough character metrics (in em) used to fake horizontal centering of the
# supergroup headers: matplotlib legends left-align every row, so the header is
# shifted right with leading spaces instead. Only the ratios matter.
_EM_PER_CHAR = 0.50      # average label character
_EM_PER_BOLD_CHAR = 0.58  # ... in the bold header
_EM_PER_SPACE = 0.30     # a space
_EM_PER_RULE = 0.62      # the box-drawing rule character (wider than average)
_RULE_CHAR = "─"    # box drawings light horizontal -- tiles into a rule

# The sample lines are not left in matplotlib's handle column: that column sits
# left of *every* label, which would put the lines left of the group titles.
# Instead the column is collapsed to almost nothing (so labels start at the
# column origin, where the titles are) and each line is redrawn `_EM_LINE` wide
# from there -- landing in the blank indent of the contrast rows, i.e. right
# under the title it belongs to.
_LEGEND_HANDLELENGTH = 0.2
_LEGEND_HANDLETEXTPAD = 0.2
_EM_HANDLE = _LEGEND_HANDLELENGTH + _LEGEND_HANDLETEXTPAD
_EM_LINE = 2.0           # length of a sample line
_EM_LINE_GAP = 0.5       # blank kept between a sample line and the text


# Unicode spaces, widest first: combined greedily they can pad a label to a
# given width far more precisely than the plain space alone (2 px at a time at
# the smallest), which is what lets the signs' colons line up exactly.
_PAD_SPACES = (
    "\u2007",   # figure space
    "\u2000",   # en quad
    "\u2004",   # three-per-em space
    "\u2005",   # four-per-em space
    "\u2009",   # thin space
    "\u2006",   # six-per-em space
    "\u200a",   # hair space
)


class _LegendMetrics:
    """Measures legend text so labels can be padded to real widths.

    Everything in the legend is a left-aligned string, so centering a header or
    lining up the signs' colons means prefixing spaces of the right total
    width. Guessing that width from character counts is what left the colons
    ragged -- "+" is more than twice as wide as "-" -- so it is measured with
    the figure's own renderer instead.
    """

    def __init__(self, fig, fontsize):
        from matplotlib.font_manager import FontProperties

        self.em = fontsize * fig.dpi / 72.0
        self._normal = FontProperties(size=fontsize)
        self._bold = FontProperties(size=fontsize, weight="bold")
        try:
            self._renderer = fig.canvas.get_renderer()
        except AttributeError:          # backends without a cached renderer
            fig.canvas.draw()
            self._renderer = fig.canvas.get_renderer()
        self._space_widths = [(s, self.w(s)) for s in _PAD_SPACES]

    def _width(self, text, prop):
        try:
            return self._renderer.get_text_width_height_descent(
                text, prop, False)[0]
        except Exception:               # non-measuring backend: rough fallback
            return len(text) * _EM_PER_CHAR * self.em

    def w(self, text):
        return self._width(text, self._normal)

    def wb(self, text):
        return self._width(text, self._bold)

    def pad(self, width):
        """Spaces adding up to (at most) `width`, within the narrowest space."""
        pad = ""
        for space, w in self._space_widths:
            while w > 0 and width >= w:
                pad += space
                width -= w
        return pad


def _line_indent(metrics=None):
    """Leading spaces that clear the redrawn sample line."""
    span = _EM_LINE + _EM_LINE_GAP
    if metrics is None:
        return " " * round(span / _EM_PER_SPACE)
    return metrics.pad(span * metrics.em)


def _resize_legend_lines(leg, fontsize):
    """Redraw every sample line `_EM_LINE` wide from the handle box origin.

    The handler-created lines live in the handle box's (unclipped) coordinate
    system, in points, so they can be extended past the collapsed box into the
    label's leading indent.
    """
    for line in leg.get_lines():
        x = np.asarray(line.get_xdata(), dtype=float)
        if x.size:                      # keep the point count: y is fixed
            # + the collapsed strip, so the line starts exactly where the
            # labels (and so the group titles) do
            x0 = x[0] + _EM_HANDLE * fontsize
            line.set_xdata(np.linspace(x0, x0 + _EM_LINE * fontsize, x.size))


def _supergroup_header_rows(sg, prefix, color, rows, blank, metrics, indent=""):
    """Header block for one supergroup, centered over its column::

                 R
         Relational signals
        --------------------  (thin grey rule)

    Returns (handle, text, color) rows. The letter and the name are one
    two-line label -- `_color_legend_texts` centers its lines against each
    other -- padded so the block sits mid-column; the rule is a separate grey
    row of box-drawing characters, as wide as the column's longest label.

    Centering is done by padding, since a legend row can only be pushed right:
    the rule is therefore shortened by the (tiny) handle strip it cannot reach
    into, which is what leaves it centered.
    """
    name = str(sg)
    handle_px = _EM_HANDLE * metrics.em
    width = handle_px + max((metrics.w(t) for _h, t, _c in rows),
                            default=metrics.wb(name))

    pad = metrics.pad((width - metrics.wb(name)) / 2 - handle_px)
    title = f"{pad}{prefix}\n{pad}{name}" if prefix else f"{pad}{name}"

    rule_w = metrics.w(_RULE_CHAR)
    n_rule = max(3, round((width - 2 * handle_px) / rule_w))
    rule_pad = metrics.pad((width - n_rule * rule_w) / 2 - handle_px)

    return [
        (blank, f"{indent}{title}", color),
        (blank, f"{indent}{rule_pad}{_RULE_CHAR * n_rule}", "0.65"),
    ]


def _build_supergroup_legend(supergroups, color_of, linestyle_for, group_labels,
                             id_of=None, line_legend=None,
                             supergroup_prefix=None, metrics=None):
    """Bold supergroup header (its shared color, carrying the ID letter) then
    one block per group, each headed by ``<ID>: <name>`` in that color and
    separated by a blank spacer row."""
    id_of = id_of or {}
    supergroup_prefix = supergroup_prefix or {}
    handles, texts, colors = [], [], []
    blank = Line2D([], [], linestyle="none")

    def add(handle, text, color=None):
        handles.append(handle)
        texts.append(text)
        colors.append(color)

    for i, (sg, groups) in enumerate(supergroups.items()):
        if i > 0:  # blank spacer row between super-groups
            add(blank, "")
        body = []
        for j, grp in enumerate(groups):
            if j > 0:  # breathing room between the sub-groups of one supergroup
                body.append((blank, "", None))
            body.extend(_group_legend_rows(
                grp, color_of, linestyle_for, group_labels, id_of, line_legend,
                metrics=metrics,
            ))
        # the header is centered over its body, so it is built once the body's
        # widest label is known
        for row in _supergroup_header_rows(
            sg, supergroup_prefix.get(sg),
            color_of.get(groups[0], None) if groups else None, body, blank,
            metrics,
        ):
            add(*row)
        for row in body:
            add(*row)
    return handles, texts, colors


def _build_supergroup_legend_columns(supergroups, color_of, linestyle_for,
                                     group_labels, id_of=None,
                                     line_legend=None, supergroup_prefix=None,
                                     metrics=None):
    """Like `_build_supergroup_legend`, but arranged so each supergroup becomes
    its own column of a horizontal (top-of-figure) legend.

    `matplotlib` fills a multi-column legend column by column, so to get one
    supergroup per column we build each column (bold header + its group rows),
    pad them all to equal height with invisible blanks, then concatenate them.
    Returns (handles, texts, colors, ncol) where ncol == number of columns.
    """
    id_of = id_of or {}
    supergroup_prefix = supergroup_prefix or {}
    blank = Line2D([], [], linestyle="none")

    columns = []  # each is a list of (handle, text, color) for one supergroup
    for sg, groups in supergroups.items():
        body = []
        for j, grp in enumerate(groups):
            if j > 0:                         # spacer between sub-groups
                body.append((blank, "", None))
            body.extend(_group_legend_rows(
                grp, color_of, linestyle_for, group_labels, id_of, line_legend,
                indent="", metrics=metrics,
            ))
        # header centered over the column, so built once its width is known
        columns.append(_supergroup_header_rows(
            sg, supergroup_prefix.get(sg),
            color_of.get(groups[0], None) if groups else None, body, blank,
            metrics,
        ) + body)

    nrows = max(len(col) for col in columns)
    for col in columns:                       # pad short columns with blanks
        col.extend([(blank, "", None)] * (nrows - len(col)))

    handles, texts, colors = [], [], []
    for col in columns:                       # concatenate -> column-major fill
        for handle, text, color in col:
            handles.append(handle)
            texts.append(text)
            colors.append(color)
    return handles, texts, colors, len(columns)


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
            texts.append(_line_indent()
                         + str(_resolve(intensity_labels, intensity)))
    return handles, texts


# ---------------------------------------------------------------------------
# Demo / convenience loader for this project's three cultural-index tables.
# ---------------------------------------------------------------------------
# Legacy loader for the old *_plot.csv tables (uni/col/pdi); replaced by
# `load_combined_pred`, which reads the fig3 files passed on the command line.
# def load_combined(tables_dir=None):
#     """Stack the three *_plot.csv tables into one tidy frame with the column
#     names `plot_ame` expects (index_name, cultural_index, conf_low, conf_high).
#     """
#     import pandas as pd
#     from pathlib import Path
#
#     if tables_dir is None:
#         raise ValueError("tables_dir cannot be empty")
#
#     tables_dir = Path(tables_dir)
#     spec = {
#         "uni_plot.csv": ("Universalism", "universalism_index"),
#         "col_plot.csv": ("Collectivism", "hofstede_collectivism"),
#         "pdi_plot.csv": ("Power distance", "hofstede_pdi"),
#     }
#     frames = []
#     for fname, (index_name, xcol) in spec.items():
#         d = pd.read_csv(tables_dir / fname)
#         d = d.rename(columns={
#             xcol: "cultural_index",
#             "conf.low": "conf_low",
#             "conf.high": "conf_high",
#         })
#         d["index_name"] = index_name
#         frames.append(d)
#     return pd.concat(frames, ignore_index=True)


# fig3 `panel` value -> display name used as the subplot key.
_PANELS = {
    "a_universalism": "Universalism",
    "b_collectivism": "Collectivism",
    "c_power_distance": "Power distance",
    "d_traditionalism": "Traditionalism",
}


def _parse_pvalue(value):
    """Parse the `p` column of fig3_pvalues_all_panels.csv (e.g. "0.035" or
    "< .001").

    Threshold strings like "< .001" are returned as the (already significant)
    upper bound; anything unparseable becomes NaN.
    """
    s = str(value).strip().lower()
    s = s.lstrip("<>=").strip()
    try:
        return float(s)
    except ValueError:
        return float("nan")


def load_combined_pred(values_file, pvalues_file, alpha=0.05):
    """Read the fig3 predicted-probability table ``values_file`` (one row per
    panel, x value and contrast) and add a boolean ``_significant`` column from
    the fig3 p-value table ``pvalues_file`` (p < ``alpha``, matched on panel +
    contrast label).

    All contrasts are kept; the caller decides how to render the
    non-significant ones. Output columns match what `plot_ame` expects
    (index_name, cultural_index, conf_low, conf_high, facet_label,
    contrast_label), plus ``x_axis`` (the axis label given in the file).
    """
    import pandas as pd
    from pathlib import Path

    # if tables_dir is None:
    #     raise ValueError("tables_dir cannot be empty")
    #
    # tables_dir = Path(tables_dir)
    # pred = pd.read_csv(tables_dir / values_file)
    # pval = pd.read_csv(tables_dir / pvalues_file)
    if values_file is None or pvalues_file is None:
        raise ValueError("values_file and pvalues_file cannot be empty")

    values_file, pvalues_file = Path(values_file), Path(pvalues_file)
    pred = pd.read_csv(values_file)
    pval = pd.read_csv(pvalues_file)

    unknown = set(pred["panel"]) - set(_PANELS)
    if unknown:
        raise KeyError(f"{values_file.name} has unknown panels {sorted(unknown)}; "
                       f"expected {list(_PANELS)}")

    # significant contrasts per panel. The p-value table names predictors
    # differently from `facet_label` (e.g. "Work experience" vs "Seniority"),
    # but contrast labels are unique within a panel, so match on those.
    pval["_p"] = pval["p"].map(_parse_pvalue)
    significant = set(
        pval.loc[pval["_p"] < alpha, ["panel", "Contrast"]]
        .itertuples(index=False, name=None)
    )
    missing = (set(zip(pred["panel"], pred["contrast_label"]))
               - set(zip(pval["panel"], pval["Contrast"])))
    if missing:
        print(f"warning: no p-value for {sorted(missing)}; drawn as "
              "non-significant")
    pred["_significant"] = [
        (panel, contrast) in significant
        for panel, contrast in zip(pred["panel"], pred["contrast_label"])
    ]

    pred = pred.rename(columns={
        "x": "cultural_index",
        "conf.low": "conf_low",
        "conf.high": "conf_high",
    })
    pred["index_name"] = pred["panel"].map(_PANELS)
    return pred


# Legend renames (data facet key -> label). `_GROUP_LABELS_LEVEL` additionally
# names the contrast each line represents: with values_to_show="positive" only
# the top-intensity level of every signal is drawn, which is not otherwise visible
# anywhere on the figure (it explains, e.g., why guilt-by-association and
# seniority sit low -- those are the "signal present" levels, and both reduce
# the probability of selection).
_GROUP_LABELS = {
    "Broker advantages": "Broker advantage",
    "Chaperone effects": "Chaperone effect",
    "Cumulative advantage": "Rich-get-richer",
    "Guilt by association": "Guilt-by-association",
}
_GROUP_LABELS_LEVEL = {
    "Broker advantages": "Broker advantage (referred)",
    "Chaperone effects": "Chaperone effect (prestigious co-author)",
    "Guilt by association": "Guilt-by-association (unethical co-author)",
    "Gender homophily": "Gender homophily (same gender)",
    "Location homophily": "Location homophily (same country)",
    "Cumulative advantage": "Rich-get-richer (much more citations)",
    "Institutional prestige": "Institutional prestige (top-ranked)",
    "Seniority": "Seniority (much more experience)",
}


TITLE = "Predicted probability of selection across cultural dimensions"


def run(values_file, pvalues_file, out_dir, version, exts=("pdf",),
        plot_type="pred", font_scale=1.0,
        bipolar=False, level_labels=False, values_to_show="positive",
        nonsignificant_alpha=0.2, alpha=0.05, show_random=False,
        show_culture_colors=False, show_sd_range=False, country_file=None,
        sd_range_style="shade", culture_strip_height=None):
    # if plot_type == "pred":
    #     df = load_combined_pred(tables_dir, alpha=alpha)
    # else:
    #     df = load_combined(tables_dir)
    if plot_type != "pred":
        raise ValueError("only plot_type='pred' is supported; the legacy 'ame' "
                         "loader (load_combined) is commented out")
    df = load_combined_pred(values_file, pvalues_file, alpha=alpha)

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
    # both poles of each dimension (low, high) with an arrow pointing left to
    # right, so the reader can read direction directly.
    if bipolar:
        poles = {
            "Universalism": ("particularistic", "universalistic"),
            "Collectivism": ("individualistic", "collectivistic"),
            "Power distance": ("low", "high power distance"),
            "Traditionalism": ("secular", "traditional"),
        }
        x_label = {name: rf"{low} $\rightarrow$ {high}"
                   for name, (low, high) in poles.items()}
    elif "x_axis" in df:
        # the fig3 table names its own axes, e.g.
        # "Universalism (z; higher = more universalistic)" -- broken before
        # the parenthesis so neighbouring labels don't run into each other
        x_label = {name: str(label).replace(" (", "\n(", 1)
                   for name, label in zip(df["index_name"], df["x_axis"])}
    else:
        x_label = {
            "Universalism": "Universalism index",
            "Collectivism": "Hofstede collectivism",
            "Power distance": "Hofstede power-distance",
            "Traditionalism": "Traditionalism index",
        }

    # respondent mean +- 1 SD per dimension: the Low / Mean / High columns of
    # the SI predicted-probability tables
    x_reference = None
    if show_sd_range:
        if country_file is None:
            raise ValueError("show_sd_range needs country_file "
                             "(fig3_country_indices.csv)")
        x_reference = respondent_sd_range(country_file)
        for name, ref in x_reference.items():
            print(f"{name}: -1 SD = {ref['low']:.2f}, M = {ref['mean']:.2f}, "
                  f"+1 SD = {ref['high']:.2f}")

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
        # the line style says how much of the signal is present (solid "+",
        # dashed "++", dotted "-", dash-dot "--"); the color says which
        # supergroup, and the ID on the line says which signal.
        linestyle_by="contrast",
        # opacity says which signal within the supergroup, spread over the
        # supergroup's size: R/A go 1.0 / 0.7 / 0.4 over three signals, G goes
        # 1.0 / 0.4 over two, so G1 and G2 (same color, same style) are as far
        # apart as R1 and R3. Non-significant lines drop to a flat value.
        alpha_by="group",
        group_alpha_min=0.4,
        nonsignificant_alpha=nonsignificant_alpha,
        ci_alpha=0.3,
        line_ids=True,                    # draw IDs on the lines
        line_id_pos="end",                # at the end of each line
        # predictions are probabilities, not effects: label accordingly and
        # drop the y=0 reference line (it would squash the axis).
        y_label="Predicted probability" if plot_type == "pred" else "AME",
        zero_line=plot_type != "pred",
        random_line=0.5 if show_random else None,
        culture_colors=_CULTURE_COLORS if show_culture_colors else None,
        x_reference=x_reference,
        x_reference_style=sd_range_style,
        # taller strip when the SD range is drawn on it
        culture_strip_height=(culture_strip_height if culture_strip_height
                              else (10.0 if show_sd_range
                                    and sd_range_style in ("strip", "box")
                                    else 6.0)),
        figsize=figsize,
        legend_loc=legend_loc,
        font_scale=font_scale,
    )
    # PNGs get a title (above the top legend, if any); PDFs (paper) do not
    title = fig.suptitle(TITLE, y=1.0, va="bottom", fontsize=19 * font_scale)
    out_dir.mkdir(parents=True, exist_ok=True)
    for ext in exts:
        title.set_visible(ext == "png")
        tag = f"_v{version}" if version else ""
        if show_sd_range:   # one file per style, so both can coexist
            tag += {"shade": "_sdrange", "brackets": "_sdbrackets",
                    "strip": "_sdstrip", "box": "_sdbox"}[sd_range_style]
        fn_out = out_dir / f"{plot_type}_supergroups_RQ2-5{tag}.{ext}"
        fig.savefig(fn_out, dpi=600, bbox_inches="tight")
        print("saved", fn_out)

if __name__ == "__main__":
    import argparse
    from pathlib import Path

    # repo root: <root>/code/scripts/plot_AME_culture.py
    root = Path(__file__).resolve().parents[2]

    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    # parser.add_argument(
    #     "--type", dest="plot_type", choices=("ame", "pred"), default="pred",
    #     help="pred (default): read fig3_values_all_panels.csv predictions "
    #          "(conf.low/conf.high as CI bands), faded where "
    #          "fig3_pvalues_all_panels.csv is not significant. "
    #          "ame: read legacy *_plot.csv marginal effects.",
    # )
    parser.add_argument(
        "--type", dest="plot_type", choices=("pred",), default="pred",
        help="pred (default, only option): predicted probabilities from "
             "--values-file (conf.low/conf.high as CI bands), faded where "
             "--pvalues-file is not significant. The legacy 'ame' type "
             "(*_plot.csv) is disabled.",
    )
    # parser.add_argument(
    #     "--tables-dir",
    #     default=root / "results" / "tables",
    # )
    parser.add_argument(
        "--values-file", required=True,
        help="CSV with the predicted values per panel/x/contrast, e.g. "
             "results/effects/fig3_values_all_panels.csv",
    )
    parser.add_argument(
        "--pvalues-file", required=True,
        help="CSV with the p-value per panel/contrast, e.g. "
             "results/effects/fig3_pvalues_all_panels.csv",
    )
    parser.add_argument(
        "--out-dir", type=Path,
        default=root / "plots" / "predprob_culture",
        help="output folder; files are named "
             "<type>_supergroups_RQ2-5[_v<version>].<ext>. A relative path is "
             "taken from the repo root (not the current directory), so "
             "'plots/predprob_culture' always means <root>/plots/...",
    )
    parser.add_argument("--version", default=None,
                        help="version tag in the output name (none by default)")
    parser.add_argument("--ext", nargs="+", default=["pdf"],
                        help="figure formats (png gets a title, pdf does not)")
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
    parser.add_argument(
        "--nonsignificant-alpha", type=float, default=0.2,
        help="opacity of everything belonging to a non-significant contrast: "
             "the line, its confidence band and its ID label on the plot. "
             "0 hides them entirely, 1 draws them like the significant ones. "
             "Only applies with --type pred (which reads the p-values).",
    )
    parser.add_argument(
        "--alpha", type=float, default=0.05,
        help="significance threshold: a contrast with p < alpha is drawn "
             "opaque, otherwise faded to --nonsignificant-alpha.",
    )
    parser.add_argument(
        "--show-random", "--show_random", dest="show_random",
        action="store_true",
        help="draw a dashed reference line at y=0.5 (random choice).",
    )
    parser.add_argument(
        "--show-culture-colors", "--show_culture_colors",
        dest="show_culture_colors", action="store_true",
        help="draw the cultural-dimension color gradient (as in the country "
             "maps: low pole brown, neutral grey at 0, high pole purple) "
             "under each x-axis.",
    )
    parser.add_argument(
        "--show-sd-range", "--show_sd_range", dest="show_sd_range",
        action="store_true",
        help="mark the respondent mean (M) and +-1 SD of each cultural index "
             "on its x-axis: a shaded band from -1 SD to +1 SD and vertical "
             "lines at -1 SD / M / +1 SD. These are the Low / Mean / High "
             "points of the SI predicted-probability tables. Computed from "
             "--country-file, weighting each country by n_respondents. Adds "
             "'_sdrange' to the output file name. Off by default.",
    )
    parser.add_argument(
        "--sd-range-style", "--sd_range_style", dest="sd_range_style",
        choices=("shade", "brackets", "strip", "box"), default="shade",
        help="how --show-sd-range is drawn. shade (default): shaded band and "
             "full-height vertical lines at -1 SD / M / +1 SD; file suffix "
             "'_sdrange'. brackets: a bracket at the top (ticks down) and one "
             "at the bottom (ticks up) spanning -1 SD to +1 SD, with a short "
             "tick at M; file suffix '_sdbrackets'. strip: only on the "
             "culture-color strip under each x-axis: '[' at -1 SD, ']' at "
             "+1 SD, a tick at M; plot area untouched; file suffix "
             "'_sdstrip'. box: also only on the strip, a rectangle from "
             "-1 SD to +1 SD with a notch at M; file suffix '_sdbox'. "
             "strip and box need --show-culture-colors.",
    )
    parser.add_argument(
        "--culture-strip-height", "--culture_strip_height",
        dest="culture_strip_height", type=float, default=None,
        help="height (points) of the --show-culture-colors strip. Default: "
             "10 with --sd-range-style strip or box, else 6.",
    )
    parser.add_argument(
        "--country-file", type=Path,
        default=root / "results" / "effects" / "fig3_country_indices.csv",
        help="country index values with n_respondents, used by "
             "--show-sd-range.",
    )
    args = parser.parse_args()
    # resolve a relative --out-dir against the repo root, so running the
    # script from another folder (e.g. results/) can't create a stray
    # results/plots/ next to the real <root>/plots/
    if not args.out_dir.is_absolute():
        args.out_dir = root / args.out_dir

    sns.set_context('paper', 1.5)

    # run(args.tables_dir, fn_out, plot_type=args.plot_type,
    run(args.values_file, args.pvalues_file, args.out_dir, args.version,
        exts=args.ext, plot_type=args.plot_type,
        font_scale=args.font_scale, bipolar=args.bipolar,
        level_labels=args.level_labels,
        values_to_show=args.values_to_show,
        nonsignificant_alpha=args.nonsignificant_alpha,
        alpha=args.alpha,
        show_random=args.show_random,
        show_culture_colors=args.show_culture_colors,
        show_sd_range=args.show_sd_range,
        country_file=args.country_file,
        sd_range_style=args.sd_range_style,
        culture_strip_height=args.culture_strip_height)
