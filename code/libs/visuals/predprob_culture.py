"""Figure 3: predicted probability of selection across cultural dimensions.

`plot_ame` is the generic plot: one subplot per `subplot_col` value (e.g. each
cultural dimension) and one line per (group, contrast). The group sets the
color (shared within a *supergroup*), the contrast the line style; a CI band
is shaded around each line and non-significant lines are faded. Short IDs
(R1+, G2-, A1++, ...) label the lines and the legend.

`plot_figure3` fills in the paper's choices (signal groups, colors, titles,
axis labels) and returns the figure; `code/scripts/plot_AME_culture.py` saves it.
"""

from __future__ import annotations

import itertools

import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import matplotlib.transforms as mtransforms
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize, TwoSlopeNorm
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.path import Path as MPath
from matplotlib.ticker import MultipleLocator

from libs.effects.contrasts import contrast_suffix, is_positive_contrast
from libs.utils.constants import (CATEGORICAL_PALETTE, CONTRAST_DISPLAY_LABELS,
                                  CULTURAL_DIMENSIONS, CULTURE_PALETTE,
                                  GROUP_COLORS, GROUP_ID_PREFIX, SIGNAL_GROUPS,
                                  SIGNAL_LABELS, SIGNAL_LABELS_WITH_LEVEL)
from libs.visuals.style import FIG_WIDTH, fontsize

TITLE = "Predicted probability of selection across cultural dimensions"

# Line style per contrast sign (linestyle_by="contrast"): solid when the signal
# is present, dashed when it is absent / weaker.
SUFFIX_LINESTYLES = {"+": "-", "++": "-", "-": "--", "--": "--"}
# Line styles cycled to tell apart groups inside one supergroup (linestyle_by="group").
GROUP_LINESTYLES = ["-", "--", ":", "-."]

# Ways to mark the respondent mean +- 1 SD on each x-axis (see `plot_ame`).
X_REFERENCE_STYLES = ("shade", "brackets", "strip", "box")

# Figure 3 axis labels: both poles of each dimension (--bipolar) or, when the
# data has no axis labels, a fixed name.
AXIS_POLES = {
    "Universalism": ("particularistic", "universalistic"),
    "Collectivism": ("individualistic", "collectivistic"),
    "Power distance": ("low", "high power distance"),
    "Traditionalism": ("secular", "traditional"),
}
FALLBACK_XLABELS = {
    "Universalism": "Universalism index",
    "Collectivism": "Hofstede collectivism",
    "Power distance": "Hofstede power-distance",
    "Traditionalism": "Traditionalism index",
}


def _resolve(mapping, key):
    """Look a key up in an optional rename mapping, falling back to the key."""
    if mapping is None:
        return key
    return mapping.get(key, key)


# ---------------------------------------------------------------------------
# Culture strip and respondent mean +- 1 SD on the x-axis
# ---------------------------------------------------------------------------
def _strip_offset_pts(ax, height_pts, gap_pts):
    """Distance (points) from the x-axis down to the centre of the culture strip:
    below the (outward) tick marks, plus a gap."""
    ticks = ax.xaxis.get_major_ticks()
    tick_len = ticks[0].tick1line.get_markersize() if ticks else 3.5
    return tick_len + gap_pts + height_pts / 2


def _below_axis(ax, pts):
    """Transform: x in data units, y fixed ``pts`` points below the x-axis."""
    return (mtransforms.blended_transform_factory(ax.transData, ax.transAxes)
            + mtransforms.ScaledTranslation(0, -pts / 72, ax.figure.dpi_scale_trans))


def _pad_tick_labels(ax, height_pts, gap_pts, extra_pts=0.0):
    """Push the x tick labels below the strip (and whatever sticks out of it)."""
    pad = plt.rcParams["xtick.major.pad"] + 2 * gap_pts + height_pts
    ax.tick_params(axis="x", pad=pad + extra_pts if extra_pts else pad)


def _draw_culture_strip(ax, colors, height_pts=2.2, gap_pts=0.55, n=400,
                        vmin=None, vmax=None):
    """Gradient strip just below the x-axis showing the dimension's colors.

    Same color rule as the country maps (`libs.visuals.maps._color_mapping`):
    the end colors sit at `vmin`/`vmax` (default: the x-limits; pass the data
    range to match the maps) and the neutral color is pinned to x=0, each side
    stretched independently. The strip spans the full x-limits, as a thick
    line collection offset in points below the axis, so its size does not
    depend on the final layout. It is rasterized (one image at savefig.dpi):
    as separate vector segments, PDF viewers anti-alias every edge and show
    seams between them.
    """
    x0, x1 = ax.get_xlim()
    cmap = LinearSegmentedColormap.from_list("culture", colors)
    vmin = x0 if vmin is None else vmin
    vmax = x1 if vmax is None else vmax
    norm = (TwoSlopeNorm(vcenter=0, vmin=vmin, vmax=vmax) if vmin < 0 < vmax
            else Normalize(vmin=vmin, vmax=vmax, clip=True))

    xs = np.linspace(x0, x1, n + 1)
    segments = [[(a, 0), (b, 0)] for a, b in zip(xs[:-1], xs[1:])]
    strip = LineCollection(
        segments, colors=cmap(norm((xs[:-1] + xs[1:]) / 2)),
        linewidths=height_pts, capstyle="butt",
        transform=_below_axis(ax, _strip_offset_pts(ax, height_pts, gap_pts)),
        clip_on=False, zorder=0, rasterized=True,
    )
    ax.add_collection(strip, autolim=False)
    ax.set_xlim(x0, x1)                         # keep the strip edge-to-edge
    _pad_tick_labels(ax, height_pts, gap_pts)


def _draw_x_reference_shade(ax, ref, fontsize, color="0.35"):
    """Shade [low, high] and draw vertical lines at low (dashed), mean (solid)
    and high (dashed), labelled "-1 SD", "M", "+1 SD" inside the top of the axes.

    A point outside the x-limits (an extrapolation, e.g. collectivism's -1 SD)
    is not drawn; its label is pinned to that edge with an outward arrow and
    its value spelled out.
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
            ax.axvline(x, color=color, linewidth=0.4, linestyle=ls, zorder=0)
            ax.text(x, 0.99, text, transform=trans, ha="center", va="top",
                    fontsize=fontsize, color=color,
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.4))
        else:                     # outside the plotted range: pin to the edge,
            left = x < x0         # one line lower so it can't hide the M label
            ax.text(x0 if left else x1, 0.94,
                    (rf"← {text} (${x:.2f}$)" if left
                     else rf"{text} (${x:.2f}$) →"),
                    transform=trans, ha="left" if left else "right",
                    va="top", fontsize=fontsize, color=color,
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.4))
    ax.set_xlim(x0, x1)


def _draw_x_reference_brackets(ax, ref, fontsize, color="0.35",
                               y_top=0.955, y_bottom=0.045, tick=0.03):
    """Two horizontal brackets spanning [low, high] -- one near the top of the
    axes (end ticks down), one near the bottom (ticks up) -- with a short tick
    at the mean. Labels "-1 SD", "M", "+1 SD" sit above the top bracket.

    An end outside the x-limits gets an outward arrowhead instead of an end
    tick, and its value is spelled out below the top bracket.
    """
    x0, x1 = ax.get_xlim()
    trans = mtransforms.blended_transform_factory(ax.transData, ax.transAxes)
    lo, m, hi = ref["low"], ref["mean"], ref["high"]
    a, b = max(lo, x0), min(hi, x1)
    style = dict(color=color, linewidth=0.45, transform=trans, clip_on=False,
                 zorder=4, solid_capstyle="butt")
    for y, d in ((y_top, -tick), (y_bottom, tick)):   # d: tick direction
        ax.plot([a, b], [y, y], **style)
        if x0 <= m <= x1:                              # mean: half-length tick
            ax.plot([m, m], [y, y + d / 2], **style)
        for x, edge, marker in ((lo, a, "<"), (hi, b, ">")):
            if x0 <= x <= x1:
                ax.plot([x, x], [y, y + d], **style)
            else:
                ax.plot([edge], [y], marker=marker, markersize=2,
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
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.4,
                              alpha=0.7))   # curves stay visible behind it
    ax.set_xlim(x0, x1)


def _draw_x_reference_strip(ax, ref, height_pts=2.2, gap_pts=0.55,
                            color="0.1", linewidth=0.75, overhang_pts=0.9,
                            arm_pts=1.3):
    """On the culture strip only: "[" at low and "]" at high, a bit taller than
    the strip (`overhang_pts`) with short inward arms (`arm_pts`), and a thin
    tick through the strip at the mean. An end outside the x-limits gets an
    outward arrowhead. Call after `_draw_culture_strip` with the same sizes.
    """
    x0, x1 = ax.get_xlim()
    on_strip = _below_axis(ax, _strip_offset_pts(ax, height_pts, gap_pts))
    half = height_pts / 2 + overhang_pts

    def shape(verts, size_pts, lw):
        # a custom marker is drawn in points around its data position, scaled
        # so its largest |coordinate| maps to markersize / 2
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
    _pad_tick_labels(ax, height_pts, gap_pts, overhang_pts + linewidth)
    ax.set_xlim(x0, x1)


def _draw_x_reference_box(ax, ref, height_pts=2.2, gap_pts=0.55,
                          color="0.1", linewidth=0.8, pad_pts=0.22, halo_pts=0.36):
    """On the culture strip only: a rectangle outlining the strip from low to
    high and a notch (downward triangle) at the mean. An end outside the
    x-limits leaves the box open with an outward arrowhead. A white border
    (`halo_pts` on each side of the line; 0 for none) sets the box off from
    the dark ends of the strip. Call after `_draw_culture_strip` with the
    same sizes.

    The sides are drawn in two passes, all in white (the border) and then all
    in `color` on top, so they join into one rectangle with square corners
    (a halo per side would cut white gaps into its neighbours).
    """
    x0, x1 = ax.get_xlim()
    centre = _strip_offset_pts(ax, height_pts, gap_pts)
    half = height_pts / 2 + pad_pts
    top, mid, bot = (_below_axis(ax, centre - half), _below_axis(ax, centre),
                     _below_axis(ax, centre + half))
    lo, m, hi = ref["low"], ref["mean"], ref["high"]
    a, b = max(lo, x0), min(hi, x1)
    passes = ([("white", linewidth + 2 * halo_pts, 5.0)] if halo_pts else []) \
        + [(color, linewidth, 5.1)]
    for c, lw, z in passes:     # border, then the box on top
        for tr in (top, bot):
            ax.plot([a, b], [0, 0], transform=tr, color=c, linewidth=lw, clip_on=False,
                    zorder=z, solid_capstyle="projecting")
        for x, edge, marker in ((lo, a, "<"), (hi, b, ">")):
            if x0 <= x <= x1:   # closed end: its two points live in different
                # transforms, so it is drawn as an annotation
                ax.annotate("", xy=(x, 0), xycoords=bot, xytext=(x, 0), textcoords=top,
                            arrowprops=dict(arrowstyle="-", color=c, linewidth=lw,
                                            shrinkA=0, shrinkB=0, capstyle="projecting"),
                            annotation_clip=False, zorder=z)
            elif c != "white":  # open end: arrowhead pointing outwards
                ax.plot([edge], [0], marker=marker, transform=mid, zorder=z,
                        markersize=1.6 + linewidth, color=c, clip_on=False,
                        markeredgewidth=0)
    if x0 <= m <= x1:           # mean notch, on top with a thin white outline
        notch_halo = ([patheffects.Stroke(linewidth=2 * halo_pts, foreground="white"),
                       patheffects.Normal()] if halo_pts else [])
        ax.plot([m], [0], marker="v", transform=top, zorder=6, markersize=1.6 + linewidth,
                color=color, clip_on=False, markeredgewidth=0, path_effects=notch_halo)
    _pad_tick_labels(ax, height_pts, gap_pts, 2 * pad_pts + linewidth + halo_pts)
    ax.set_xlim(x0, x1)


_X_REFERENCE_KEY_TEXT = "Range of respondents"


def _draw_x_reference_key(fig, left_text, bottom_text, colors, style, height_pts,
                          fontsize, width_in=1.1):
    """A key for the respondent range drawn on the culture strip ("strip" or
    "box"): a short strip with the range from -1 to +1 SD, ticks labelled
    "-1 SD", "Mean", "+1 SD" under a centered title. Its left edge lines up with the
    legend text `left_text` and its bottom with `bottom_text`. Drawn by the
    panels' own functions, so it matches them. Call once the layout is final.
    """
    fig.canvas.draw()
    to_in = fig.dpi_scale_trans.inverted()
    left_in = left_text.get_window_extent().transformed(to_in).x0
    bottom_in = bottom_text.get_window_extent().transformed(to_in).y0
    fw, fh = fig.get_size_inches()
    ax = fig.add_axes((left_in / fw, bottom_in / fh, width_in / fw, 1e-6))
    ax.set_xlim(-2, 2)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.set_yticks([])
    ax.tick_params(axis="x", length=0, labelsize=0.8 * fontsize)
    _draw_culture_strip(ax, colors, height_pts)
    ref = {"low": -1.0, "mean": 0.0, "high": 1.0}
    if style == "strip":
        _draw_x_reference_strip(ax, ref, height_pts)
    else:
        _draw_x_reference_box(ax, ref, height_pts)
    ax.set_xticks([-1, 0, 1], ["−1 SD", "Mean", "+1 SD"])
    ax.set_title(_X_REFERENCE_KEY_TEXT, fontsize=0.85 * fontsize, fontweight="normal", pad=3)   # centered, clear of the notch

    # lift the key so the bottom of its tick labels sits on `bottom_in`
    fig.canvas.draw()
    lift = (bottom_in - ax.get_tightbbox().transformed(to_in).y0) / fh
    x, y, w, h = ax.get_position().bounds
    ax.set_position((x, y + lift, w, h))
    return ax


# ---------------------------------------------------------------------------
# Main plot
# ---------------------------------------------------------------------------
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
    values_to_show="all",       # "all" | "positive" | "negative"
    positive_labels=None,       # intensity values counted as "positive"; None:
                                # `is_positive_contrast`
    significance_col=None,      # optional bool column: False rows are faded
                                # (line, band and ID label)
    # styling
    palette=None,               # {group: color} or a list of colors
    supergroups=None,           # {supergroup: [group, ...]}: groups share the
                                # supergroup's color
    supergroup_colors=None,     # {supergroup: color} (auto if None)
    linestyles=None,            # {group: linestyle}; auto-cycled within each
                                # supergroup when None
    linestyle_by="group",       # "group": one style per group. "contrast": the
                                # style says the sign of the contrast (solid
                                # +/++, dashed -/--), shared by every group
    contrast_linestyles=None,   # {sign: linestyle} overriding SUFFIX_LINESTYLES
    # short IDs (e.g. R1, G2, A3) in the legend and on the lines
    group_ids=None,             # {group: id}; auto-built from supergroups
    supergroup_id_prefix=None,  # {supergroup: letter} for auto IDs
    line_ids=False,             # write each line's ID next to it
    line_id_pos="end",          # "end" | "start"
    id_fontsize=None,           # line-ID size in points; None: 0.9 x legend
    positive_alpha=1.0,
    negative_alpha=0.8,
    alpha_by="group",           # "contrast": opacity says positive/negative.
                                # "group": opacity says which group inside a
                                # supergroup (1st opaque, later ones fainter)
    group_alpha_step=None,      # fixed opacity drop per group (alpha_by="group");
                                # None spreads 1.0 -> group_alpha_min
    group_alpha_min=0.4,        # opacity of the last group of a supergroup
    group_alphas=None,          # {group: alpha} overriding the ramp
    nonsignificant_alpha=0.2,   # opacity of a non-significant line, band and ID
                                # (absolute with alpha_by="group"); 0 hides them
    linewidth=0.75,
    show_ci=True,
    ci_alpha=0.3,
    zero_line=True,             # horizontal reference line at y=0
    random_line=None,           # y of a dashed "random" reference line (e.g. 0.5)
    culture_colors=None,        # colors of a gradient strip under each x-axis
                                # (low pole -> high pole, neutral at x=0)
    culture_strip_height=2.2,   # strip height, in points
    x_reference=None,           # {subplot: {"low", "mean", "high"}}: marks the
                                # respondent mean +- 1 SD on the x-axis
    x_reference_style="shade",  # one of X_REFERENCE_STYLES: "shade" (band and
                                # vertical lines), "brackets" (top and bottom
                                # brackets), "strip" ("[ ]" on the culture
                                # strip), "box" (rectangle on the strip);
                                # strip / box need culture_colors
    figsize=(5.8, 2.5),         # inches, as printed
    ncols=None,
    sort_x=True,
    x_tick_step=None,           # spacing of the x ticks; None: matplotlib's choice
    sharey=True,
    font_scale=1.0,             # multiplies every font size of the style
    # rename mappings (all optional dicts)
    subplot_titles=None,        # {subplot: title}
    group_labels=None,          # {group: legend name}
    intensity_labels=None,      # {intensity: legend entry}
    x_label=None,               # str, or {subplot: xlabel}
    y_label="AME",
    # ordering
    subplot_order=None,
    group_order=None,
    legend_title=None,
    legend_loc="right",         # "right": vertical legend beside the figure;
                                # "top": one column per supergroup above it
):
    """Plot conditional AME / predicted-probability lines, one subplot per
    ``subplot_col`` value.

    Returns ``(fig, axes_by_subplot)`` where ``axes_by_subplot`` maps each
    subplot value to its Axes.
    """
    df = data.copy()
    _check_options(values_to_show, linestyle_by, alpha_by, legend_loc,
                   x_reference, x_reference_style, culture_colors)

    # --- font sizes: the style's (`paper.mplstyle`), scaled by one knob ------
    title_fs = fontsize("axes.titlesize", font_scale)
    xlabel_fs = fontsize("axes.labelsize", font_scale)
    ylabel_fs = fontsize("axes.labelsize", font_scale)
    tick_fs = fontsize("xtick.labelsize", font_scale)
    legend_fs = fontsize("legend.fontsize", font_scale)
    id_fs = (id_fontsize or 0.9 * fontsize("legend.fontsize")) * font_scale

    # --- positive contrasts and significance --------------------------------
    if positive_labels is not None:
        df["_is_positive"] = df[intensity_col].isin(set(positive_labels))
    else:
        df["_is_positive"] = df[intensity_col].map(is_positive_contrast)
    # significance only fades lines; it never filters them
    df["_sig"] = df[significance_col].astype(bool) if significance_col is not None else True

    if values_to_show == "positive":
        df = df[df["_is_positive"]]
    elif values_to_show == "negative":
        df = df[~df["_is_positive"]]
    if df.empty:
        raise ValueError("No rows to plot after applying `values_to_show` filter.")

    # --- ordering of subplots and groups ------------------------------------
    if subplot_order is None:
        subplot_order = list(dict.fromkeys(df[subplot_col]))
    if group_order is None:
        group_order = list(dict.fromkeys(df[group_col]))

    # --- color and line style per group (supergroups take precedence) -------
    if supergroups is not None:
        color_of, linestyle_of, group_order = _derive_supergroup_styles(
            supergroups, supergroup_colors, linestyles, group_order)
    else:
        if palette is None:
            cycle = itertools.cycle(CATEGORICAL_PALETTE)
            color_of = {g: next(cycle) for g in group_order}
        elif isinstance(palette, dict):
            color_of = palette
        else:
            color_of = {g: c for g, c in zip(group_order, palette)}
        linestyle_of = dict(linestyles or {})

    # line style and opacity resolvers, shared by the lines and the legend
    suffix_styles = {**SUFFIX_LINESTYLES, **(contrast_linestyles or {})}
    if linestyle_by == "contrast":
        def linestyle_for(grp, contrast):
            return suffix_styles.get(contrast_suffix(contrast), "-")
    else:
        def linestyle_for(grp, contrast):
            return linestyle_of.get(grp, "-")

    if alpha_by == "group":
        alpha_of = _derive_group_alphas(supergroups, group_order,
                                        group_alpha_step, group_alpha_min)
        alpha_of.update(group_alphas or {})

        def alpha_for(grp, is_positive):
            return alpha_of.get(grp, 1.0)
    else:
        def alpha_for(grp, is_positive):
            return positive_alpha if is_positive else negative_alpha

    # --- one ID per drawn line ----------------------------------------------
    # A group drawn as a single line keeps its bare ID (R1); a group drawn as
    # several lines gets signed IDs (R1+/R1-, A1++/A1+/A1-/A1--).
    id_of = _build_group_ids(group_ids, supergroups, supergroup_id_prefix)
    contrasts_of, positive_of = {}, {}
    for (grp, contrast), g in df.groupby([group_col, intensity_col], sort=False):
        contrasts_of.setdefault(grp, []).append(contrast)
        positive_of[(grp, contrast)] = bool(g["_is_positive"].iloc[0])
    line_id_of = {}
    for grp, contrasts in contrasts_of.items():
        base = id_of.get(grp)
        if base:
            for contrast in contrasts:
                line_id_of[(grp, contrast)] = (
                    base + _sign_glyph(contrast_suffix(contrast)) if len(contrasts) > 1 else base)

    # --- figure / axes grid -------------------------------------------------
    n = len(subplot_order)
    ncols = ncols or n
    nrows = int(np.ceil(n / ncols))
    fig, axarr = plt.subplots(nrows, ncols, figsize=figsize, sharey=sharey, squeeze=False)
    flat_axes = axarr.ravel()
    axes_by_subplot = {}

    for i, sp in enumerate(subplot_order):
        ax = flat_axes[i]
        axes_by_subplot[sp] = ax
        sub = df[df[subplot_col] == sp]
        anchors = {}  # line ID -> (x, y, color, is_sig, rank) of its label

        # lines and CI bands, one per (group, contrast)
        for (grp, intensity), g in sub.groupby([group_col, intensity_col], sort=False):
            if sort_x:
                g = g.sort_values(x_col)
            is_positive = bool(g["_is_positive"].iloc[0])
            is_sig = bool(g["_sig"].iloc[0])
            color = color_of.get(grp, "0.5")
            alpha = alpha_for(grp, is_positive)
            if not is_sig:   # absolute fade with alpha_by="group", relative otherwise
                alpha = nonsignificant_alpha if alpha_by == "group" else alpha * nonsignificant_alpha

            # label anchor: a shared ID prefers a significant, then positive,
            # then the most extreme line
            lid = line_id_of.get((grp, intensity))
            if line_ids and lid:
                row = g.iloc[-1] if line_id_pos == "end" else g.iloc[0]
                rank = (is_sig, is_positive, abs(row[y_col]))
                prev = anchors.get(lid)
                if prev is None or rank > prev[4]:
                    anchors[lid] = (row[x_col], row[y_col], color, is_sig, rank)

            ax.plot(g[x_col], g[y_col], color=color, alpha=alpha, linewidth=linewidth,
                    linestyle=linestyle_for(grp, intensity),
                    zorder=(3 if is_positive else 2) - (0 if is_sig else 1.5))
            if show_ci and conf_low_col in g and conf_high_col in g:
                ax.fill_between(g[x_col], g[conf_low_col], g[conf_high_col],
                                color=color, alpha=ci_alpha * alpha,   # tracks its line
                                linewidth=0, zorder=1)

        # reference lines and the respondent range inside the plot
        if zero_line:
            ax.axhline(0, color="0.55", linewidth=0.35, zorder=0)
        if random_line is not None:
            ax.axhline(random_line, color="0.35", linewidth=0.4,
                       linestyle=(0, (5, 3)), zorder=0)
        ref = (x_reference or {}).get(sp)
        if ref is not None and x_reference_style == "brackets":
            _draw_x_reference_brackets(ax, ref, 0.85 * tick_fs)
        elif ref is not None and x_reference_style == "shade":
            _draw_x_reference_shade(ax, ref, 0.85 * tick_fs)

        # titles, labels, spines
        ax.set_title(_resolve(subplot_titles, sp), fontsize=title_fs, fontweight="bold", pad=3.6)
        if isinstance(x_label, dict):
            ax.set_xlabel(x_label.get(sp, ""), fontsize=xlabel_fs)
        else:
            ax.set_xlabel(x_label if x_label is not None else _resolve(subplot_titles, sp),
                          fontsize=xlabel_fs)
        ax.tick_params(labelsize=tick_fs)
        if x_tick_step:
            ax.xaxis.set_major_locator(MultipleLocator(x_tick_step))
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        # culture strip and the respondent range on it
        if culture_colors:
            _draw_culture_strip(ax, culture_colors, culture_strip_height,
                                vmin=sub[x_col].min(), vmax=sub[x_col].max())
        if ref is not None and x_reference_style == "strip":
            _draw_x_reference_strip(ax, ref, culture_strip_height)
        elif ref is not None and x_reference_style == "box":
            _draw_x_reference_box(ax, ref, culture_strip_height)

        if line_ids and anchors:
            _annotate_line_ids(ax, anchors, line_id_pos, id_fs, nonsignificant_alpha)

    # y label on the first column only; hide unused axes
    for r in range(nrows):
        axarr[r, 0].set_ylabel(y_label, fontsize=ylabel_fs)
    for j in range(n, len(flat_axes)):
        flat_axes[j].set_visible(False)

    # --- legend -------------------------------------------------------------
    horizontal = legend_loc == "top"
    line_legend = dict(contrasts_of=contrasts_of, line_id_of=line_id_of,
                       positive_of=positive_of, intensity_labels=intensity_labels,
                       alpha_for=alpha_for)
    metrics = _LegendMetrics(fig, legend_fs)   # text widths, for exact padding
    legend_ncol, legend_colors = 1, None
    if supergroups is not None:
        prefixes = _supergroup_prefixes(supergroups, id_of, supergroup_id_prefix)
        columns = _supergroup_legend_columns(
            supergroups, color_of, linestyle_for, group_labels, id_of, line_legend,
            prefixes, metrics, indent="" if horizontal else "   ")
        legend_handles, legend_texts, legend_colors = (
            _stack_columns(columns) if horizontal else _chain_columns(columns))
        legend_ncol = len(columns) if horizontal else 1
    else:
        legend_handles, legend_texts = _build_grouped_legend(
            df, group_order, group_col, intensity_col, color_of,
            positive_alpha, negative_alpha, group_labels, intensity_labels, values_to_show)

    common = dict(frameon=False, handlelength=_LEGEND_HANDLELENGTH,
                  handletextpad=_LEGEND_HANDLETEXTPAD, fontsize=legend_fs, title=legend_title)
    if horizontal:
        leg = fig.legend(legend_handles, legend_texts, loc="upper center",
                         bbox_to_anchor=(0.5, 1.0), ncol=legend_ncol, columnspacing=2.5,
                         labelspacing=0.5, **common)
    else:
        leg = fig.legend(legend_handles, legend_texts, loc="center left",
                         bbox_to_anchor=(0.84, 0.5), labelspacing=0.85, **common)
    _color_legend_texts(leg, legend_colors)
    _resize_legend_lines(leg, legend_fs)

    # make room for the legend, measured once rendered: a band above the
    # subplots (top), or a taller figure when it does not fit beside them
    needed = _rendered_height_inches(fig, leg) + 0.09
    if horizontal:
        fig.set_figheight(figsize[1] + needed)
        fig.tight_layout(rect=(0, 0, 1, 1 - needed / (figsize[1] + needed)))
    else:
        if needed > figsize[1]:
            fig.set_figheight(needed)
        fig.tight_layout(rect=(0, 0, 0.83, 1))

    # key to the respondent range on the culture strip: in the first legend
    # column, its bottom level with the legend's last row
    if x_reference is not None and x_reference_style in ("strip", "box") and horizontal:
        texts = leg.get_texts()
        first_row = next(t for t in texts[:len(texts) // legend_ncol] if t.get_text().strip())
        last_row = [t for t in texts if t.get_text().strip()][-1]
        _draw_x_reference_key(fig, first_row, last_row, culture_colors, x_reference_style,
                              culture_strip_height, legend_fs)
    return fig, axes_by_subplot


def _check_options(values_to_show, linestyle_by, alpha_by, legend_loc,
                   x_reference, x_reference_style, culture_colors):
    """Fail early on an unknown option value."""
    choices = {"values_to_show": (values_to_show, ("all", "positive", "negative")),
               "linestyle_by": (linestyle_by, ("group", "contrast")),
               "alpha_by": (alpha_by, ("group", "contrast")),
               "legend_loc": (legend_loc, ("right", "top")),
               "x_reference_style": (x_reference_style, X_REFERENCE_STYLES)}
    for name, (value, allowed) in choices.items():
        if value not in allowed:
            raise ValueError(f"{name} must be one of {allowed}, got {value!r}")
    if x_reference and x_reference_style in ("strip", "box") and not culture_colors:
        raise ValueError(f"x_reference_style={x_reference_style!r} draws on the culture "
                         "strip: pass culture_colors (--show-culture-colors)")


def _build_group_ids(group_ids, supergroups, supergroup_id_prefix):
    """{group: short id}. Explicit `group_ids` win; otherwise <prefix><n> within
    each supergroup (R1, R2, G1, ...)."""
    if group_ids:
        return dict(group_ids)
    id_of = {}
    for sg, groups in (supergroups or {}).items():
        prefix = (supergroup_id_prefix or {}).get(sg) or next(
            (c for c in str(sg) if c.isalnum()), "X").upper()
        for n, grp in enumerate(groups, start=1):
            id_of[grp] = f"{prefix}{n}"
    return id_of


def _annotate_line_ids(ax, anchors, pos, fontsize, faded_alpha=0.4):
    """Write each line's ID at its start/end, spread vertically so labels do
    not overlap, with a thin connector. Non-significant labels are dimmed."""
    items = [(lid, x, y, c, 1.0 if is_sig else faded_alpha)
             for lid, (x, y, c, is_sig, _rank) in anchors.items()]
    if not items:
        return
    items.sort(key=lambda t: t[2])  # by y

    y0, y1 = ax.get_ylim()
    x0, x1 = ax.get_xlim()
    # 5% of the axis per label, but never more than fits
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
        ax.annotate(gid, xy=(x, y), xytext=(x_text, y_disp),
                    color=color, fontsize=fontsize, fontweight="bold", alpha=alpha,
                    va="center", ha=ha, annotation_clip=False,
                    arrowprops=dict(arrowstyle="-", color=color, lw=0.3, alpha=0.7 * alpha,
                                    shrinkA=0, shrinkB=0.7))


def _derive_supergroup_styles(supergroups, supergroup_colors, linestyles, group_order):
    """Per-group color (the supergroup's) and line style (cycled within the
    supergroup unless given). Groups outside any supergroup are grey.
    Returns (color_of, linestyle_of, ordered groups)."""
    color_cycle = itertools.cycle(CATEGORICAL_PALETTE)
    color_of, linestyle_of, ordered = {}, dict(linestyles or {}), []
    for sg, groups in supergroups.items():
        if supergroup_colors and sg in supergroup_colors:
            sg_color = supergroup_colors[sg]
        else:
            sg_color = next(color_cycle)
        ls_cycle = itertools.cycle(GROUP_LINESTYLES)
        for grp in groups:
            color_of[grp] = sg_color
            linestyle_of.setdefault(grp, next(ls_cycle))
            ordered.append(grp)
    for grp in group_order:
        if grp not in color_of:
            color_of[grp] = "0.5"
            ordered.append(grp)
    return color_of, linestyle_of, ordered


def _derive_group_alphas(supergroups, group_order, step, min_alpha):
    """{group: alpha} ramping down with its position in its supergroup.

    The first group is opaque and the last sits at `min_alpha` (three groups:
    1.0 / 0.7 / 0.4; two: 1.0 / 0.4), so every supergroup uses the full range.
    A fixed `step` drops that much per position instead. Groups outside any
    supergroup stay opaque.
    """
    alpha_of = {}
    for groups in (supergroups or {}).values():
        n = len(groups)
        spread = step if step is not None else ((1.0 - min_alpha) / (n - 1) if n > 1 else 0.0)
        for i, grp in enumerate(groups):
            alpha_of[grp] = max(1.0 - spread * i, min_alpha)
    for grp in group_order:
        alpha_of.setdefault(grp, 1.0)
    return alpha_of


def _rendered_height_inches(fig, artist):
    """Height of a drawn artist (the legend) in inches; 0 if it cannot be measured."""
    try:
        fig.canvas.draw()
        return artist.get_window_extent().height / fig.dpi
    except Exception:
        return 0.0


# ---------------------------------------------------------------------------
# Legend
# ---------------------------------------------------------------------------
# A legend left-aligns every row, so headers are centered and the signs'
# colons aligned by prefixing measured Unicode spaces. The sample lines are
# redrawn `_EM_LINE` wide past a collapsed handle column, so they sit under
# the group title they belong to.
_EM_PER_CHAR = 0.50      # rough width of a character, when text cannot be measured
_EM_PER_SPACE = 0.30     # a space
_RULE_CHAR = "─"         # box drawings light horizontal -- tiles into a rule
_LEGEND_HANDLELENGTH = 0.2
_LEGEND_HANDLETEXTPAD = 0.2
_EM_HANDLE = _LEGEND_HANDLELENGTH + _LEGEND_HANDLETEXTPAD
_EM_LINE = 2.0           # length of a sample line
_EM_LINE_GAP = 0.5       # blank kept between a sample line and the text
# Unicode spaces, widest first: combined greedily they pad a label to a width
# far more precisely than the plain space alone.
_PAD_SPACES = (" ", " ", " ", " ", " ", " ", " ")
# The ASCII hyphen reads as a speck next to "+": use the typographic minus.
_SIGN_GLYPH = {"-": "−"}


class _LegendMetrics:
    """Measures legend text with the figure's renderer, so labels can be
    padded to real widths ("+" is more than twice as wide as "-")."""

    def __init__(self, fig, fontsize):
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
            return self._renderer.get_text_width_height_descent(text, prop, False)[0]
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


def _sign_glyph(sign):
    """Display form of a contrast sign ("-" -> a full-width minus)."""
    return "".join(_SIGN_GLYPH.get(ch, ch) for ch in sign)


def _aligned_sign(sign, signs, metrics):
    """Right-align a sign against the widest sign of its group (measured), so
    the colons that follow line up."""
    glyph = _sign_glyph(sign)
    widest = max(metrics.w(_sign_glyph(s)) for s in signs)
    return metrics.pad(widest - metrics.w(glyph)) + glyph


def _line_indent(metrics=None):
    """Leading spaces that clear the redrawn sample line."""
    span = _EM_LINE + _EM_LINE_GAP
    if metrics is None:
        return " " * round(span / _EM_PER_SPACE)
    return metrics.pad(span * metrics.em)


def _supergroup_prefixes(supergroups, id_of, supergroup_id_prefix=None):
    """{supergroup: ID letter}, given or read back off its groups' IDs (R1 -> R)."""
    prefixes = {}
    for sg, groups in supergroups.items():
        if supergroup_id_prefix and sg in supergroup_id_prefix:
            prefixes[sg] = supergroup_id_prefix[sg]
            continue
        gid = next((id_of.get(g) for g in groups if id_of.get(g)), None)
        prefixes[sg] = "".join(c for c in str(gid) if not c.isdigit()) if gid else None
    return prefixes


def _group_legend_rows(grp, color_of, linestyle_for, group_labels, id_of,
                       line_legend, indent="   ", metrics=None):
    """(handle, text, color) rows of one group: its ID and name in its color
    and, when drawn as several lines, one row per contrast with its sign and
    line style::

        R1: Broker advantages
          + : Referred by someone trusted
          − : Not referred by someone trusted
    """
    blank = Line2D([], [], linestyle="none")
    color = color_of.get(grp, "0.5")
    gid = id_of.get(grp)
    label = str(_resolve(group_labels, grp))
    named = f"{gid}: {label}" if gid else label
    contrasts = line_legend["contrasts_of"].get(grp, [])
    alpha_for = line_legend["alpha_for"]

    if len(contrasts) <= 1:   # the row carries the line itself
        handle = Line2D([], [], color=color, linewidth=0.9,
                        linestyle=linestyle_for(grp, contrasts[0]) if contrasts else "-",
                        alpha=alpha_for(grp, True))
        return [(handle, f"{indent}{_line_indent(metrics)}{named}", color)]

    # contrast rows start under the title's text (past "R1: "), where the
    # sample line is redrawn
    signs = [contrast_suffix(c) for c in contrasts]
    id_width = metrics.wb(f"{gid}: ") if gid else 0.0
    title_indent = metrics.pad(max(id_width, (_EM_LINE + _EM_LINE_GAP) * metrics.em))
    rows = [(blank, f"{indent}{named}", color)]
    for contrast, sign in zip(contrasts, signs):
        is_positive = line_legend["positive_of"].get((grp, contrast), True)
        handle = Line2D([], [], color=color, linewidth=0.9,
                        linestyle=linestyle_for(grp, contrast), alpha=alpha_for(grp, is_positive))
        text = "{}{}{}: {}".format(indent, title_indent, _aligned_sign(sign, signs, metrics),
                                   _resolve(line_legend["intensity_labels"], contrast))
        rows.append((handle, text, None))
    return rows


def _supergroup_header_rows(sg, prefix, color, rows, blank, metrics, indent=""):
    """Header of one supergroup, centered over its rows: the ID letter over the
    name (one two-line label) and a thin grey rule as wide as the longest row.
    Centering is done by padding, so the rule is shortened by the handle strip
    it cannot reach into."""
    name = str(sg)
    handle_px = _EM_HANDLE * metrics.em
    width = handle_px + max((metrics.w(t) for _h, t, _c in rows), default=metrics.wb(name))

    pad = metrics.pad((width - metrics.wb(name)) / 2 - handle_px)
    title = f"{pad}{prefix}\n{pad}{name}" if prefix else f"{pad}{name}"

    rule_w = metrics.w(_RULE_CHAR)
    n_rule = max(3, round((width - 2 * handle_px) / rule_w))
    rule_pad = metrics.pad((width - n_rule * rule_w) / 2 - handle_px)
    return [(blank, f"{indent}{title}", color),
            (blank, f"{indent}{rule_pad}{_RULE_CHAR * n_rule}", "0.65")]


def _supergroup_legend_columns(supergroups, color_of, linestyle_for, group_labels,
                               id_of, line_legend, prefixes, metrics, indent):
    """One list of (handle, text, color) rows per supergroup: its header, then
    its groups separated by blank rows."""
    blank = Line2D([], [], linestyle="none")
    columns = []
    for sg, groups in supergroups.items():
        body = []
        for j, grp in enumerate(groups):
            if j > 0:
                body.append((blank, "", None))
            body.extend(_group_legend_rows(grp, color_of, linestyle_for, group_labels,
                                           id_of, line_legend, indent=indent, metrics=metrics))
        # the header is centered over the body, so it is built last
        header = _supergroup_header_rows(sg, prefixes.get(sg),
                                         color_of.get(groups[0], None) if groups else None,
                                         body, blank, metrics)
        columns.append(header + body)
    return columns


def _chain_columns(columns):
    """Vertical legend: columns one after the other, a blank row in between."""
    rows = []
    for i, col in enumerate(columns):
        if i > 0:
            rows.append((Line2D([], [], linestyle="none"), "", None))
        rows.extend(col)
    handles, texts, colors = zip(*rows)
    return list(handles), list(texts), list(colors)


def _stack_columns(columns):
    """Horizontal legend: matplotlib fills columns first, so pad every column
    to the same height with blanks and concatenate them."""
    blank = Line2D([], [], linestyle="none")
    nrows = max(len(col) for col in columns)
    rows = [row for col in columns for row in col + [(blank, "", None)] * (nrows - len(col))]
    handles, texts, colors = zip(*rows)
    return list(handles), list(texts), list(colors)


def _build_grouped_legend(df, group_order, group_col, intensity_col, color_of,
                          positive_alpha, negative_alpha, group_labels,
                          intensity_labels, values_to_show):
    """Legend without supergroups: a bold header per group, then its contrasts
    (positive first)."""
    handles, texts = [], []
    blank = Line2D([], [], linestyle="none")
    for grp in group_order:
        g = df[df[group_col] == grp]
        if g.empty:
            continue
        handles.append(blank)
        texts.append(r"$\bf{" + str(_resolve(group_labels, grp)).replace(" ", r"\ ") + "}$")
        seen = list(dict.fromkeys(zip(g[intensity_col], g["_is_positive"])))
        seen.sort(key=lambda t: (not t[1]))
        for intensity, is_positive in seen:
            if values_to_show == "positive" and not is_positive:
                continue
            if values_to_show == "negative" and is_positive:
                continue
            handles.append(Line2D([], [], color=color_of.get(grp, "0.5"),
                                  alpha=positive_alpha if is_positive else negative_alpha,
                                  linewidth=0.9))
            texts.append(_line_indent() + str(_resolve(intensity_labels, intensity)))
    return handles, texts


def _color_legend_texts(leg, colors):
    """Color and bold the header rows of a legend (supergroup headers, group
    names); the grey rule is colored only. Done after the fact because
    mathtext bold renders the hyphens of "In-group" as minus signs."""
    if not colors:
        return
    for text, color in zip(leg.get_texts(), colors):
        if color is None:
            continue
        text.set_color(color)
        if _RULE_CHAR in text.get_text():
            continue
        text.set_fontweight("bold")
        text.set_multialignment("center")   # "R" centered over "Relational signals"


def _resize_legend_lines(leg, fontsize):
    """Redraw every sample line `_EM_LINE` wide from where the labels start."""
    for line in leg.get_lines():
        x = np.asarray(line.get_xdata(), dtype=float)
        if x.size:
            x0 = x[0] + _EM_HANDLE * fontsize
            line.set_xdata(np.linspace(x0, x0 + _EM_LINE * fontsize, x.size))


# ---------------------------------------------------------------------------
# Figure 3
# ---------------------------------------------------------------------------
def figure3_xlabels(df, bipolar: bool) -> dict:
    """x-axis label per dimension: both poles with an arrow (``bipolar``), else
    the axis label given in the data (broken before its parenthesis), else a
    fixed name."""
    if bipolar:
        return {name: f"{low} → {high}" for name, (low, high) in AXIS_POLES.items()}
    if "x_axis" in df:
        return {name: str(label).replace(" (", "\n(", 1)
                for name, label in zip(df["index_name"], df["x_axis"])}
    return dict(FALLBACK_XLABELS)


def plot_figure3(df, *, values_to_show="positive", level_labels=False, bipolar=False,
                 nonsignificant_alpha=0.2, show_random=False, show_culture_colors=False,
                 x_reference=None, sd_range_style="shade", culture_strip_height=None,
                 font_scale=1.0):
    """Figure 3 from `libs.effects.load_fig3` data: one panel per dimension,
    lines colored by signal group, styled by contrast sign, faded when not
    significant.

    ``level_labels`` names the plotted level in the legend (only with
    ``values_to_show="positive"``); ``x_reference`` marks the respondent
    mean +- 1 SD (`libs.effects.respondent_sd_range`) in ``sd_range_style``.
    Four dimensions get a top legend on a wide figure; fewer, a side legend.
    """
    wide = df["index_name"].nunique() >= 4
    if culture_strip_height is None or culture_strip_height == 0:   # taller with the range on it
        culture_strip_height = 3.6 if x_reference and sd_range_style in ("strip", "box") else 2.2
    # the legend names every contrast once more than one per signal is drawn
    labels = (SIGNAL_LABELS_WITH_LEVEL if level_labels and values_to_show == "positive"
              else SIGNAL_LABELS)
    titles = {d.label: f"{d.panel[0]}) {d.label}" for d in CULTURAL_DIMENSIONS.values()}

    fig, _ = plot_ame(
        df,
        values_to_show=values_to_show,
        significance_col="_significant",
        subplot_titles=titles,
        x_label=figure3_xlabels(df, bipolar),
        supergroups=SIGNAL_GROUPS,
        supergroup_colors=GROUP_COLORS,
        supergroup_id_prefix=GROUP_ID_PREFIX,
        group_labels=labels,
        intensity_labels=CONTRAST_DISPLAY_LABELS,
        linestyle_by="contrast",      # style: how much of the signal is present
        alpha_by="group",             # opacity: which signal within its group
        group_alpha_min=0.4,
        nonsignificant_alpha=nonsignificant_alpha,
        ci_alpha=0.3,
        line_ids=True,
        line_id_pos="end",
        y_label="Predicted probability",
        zero_line=False,              # probabilities: a y=0 line would squash the axis
        random_line=0.5 if show_random else None,
        culture_colors=CULTURE_PALETTE if show_culture_colors else None,
        x_reference=x_reference,
        x_reference_style=sd_range_style,
        culture_strip_height=culture_strip_height,
        x_tick_step=1,                # a tick per SD
        figsize=(FIG_WIDTH["full"], 2.7) if wide else (0.8 * FIG_WIDTH["full"], 2.2),
        legend_loc="top" if wide else "right",
        font_scale=font_scale,
    )
    return fig
