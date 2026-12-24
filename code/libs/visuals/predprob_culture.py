"""Figure 3: predicted probability of selection across cultural dimensions.

One panel per cultural dimension and one line per signal level (contrast): the
signal group sets the color (`GROUP_COLORS`), the position of the signal in
its group the opacity, the sign of the contrast the line style (solid when the
signal is present, dashed when absent / weaker); a CI band is shaded around
each line and non-significant lines are faded. Line IDs (R1+, G2-, A1++, ...,
`libs.effects.contrasts`) label the lines and the legend. Optionally: a
culture-colored strip under each x-axis and the respondent mean -/+ 1 SD in
one of `X_REFERENCE_STYLES`.

`plot_figure3` returns the figure; `code/scripts_py/plot_AME_culture.py` saves it.
"""

from __future__ import annotations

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
from libs.utils.constants import (CONTRAST_DISPLAY_LABELS, CULTURAL_DIMENSIONS, CULTURE_PALETTE,
                                  GROUP_COLORS, GROUP_ID_PREFIX, SIGNAL_GROUPS, SIGNAL_IDS,
                                  SIGNAL_LABELS, SIGNAL_LABELS_WITH_LEVEL)
from libs.visuals.style import FIG_WIDTH, center_arrows, fontsize, minus

TITLE = "Predicted probability of selection across cultural dimensions"

# Line style per contrast sign: solid when the signal is present, dashed when
# it is absent / weaker.
SUFFIX_LINESTYLES = {"+": "-", "++": "-", "-": "--", "--": "--"}
# Ways to mark the respondent mean +- 1 SD on each x-axis.
X_REFERENCE_STYLES = ("shade", "brackets", "strip", "box")
VALUES_TO_SHOW = ("all", "positive", "negative")
# Opacity of the last signal of a group (the first is opaque), and of the CI bands.
GROUP_ALPHA_MIN, CI_ALPHA = 0.4, 0.3
LINEWIDTH = 0.75
FIGSIZE = (FIG_WIDTH["full"], 2.7)   # inches, as printed, before the legend band
Y_LABEL = "Predicted probability"
RANDOM_COLOR = "0.35"                # dashed random-choice line at 0.5
# Columns of `libs.effects.load_fig3`.
PANEL, X, Y, CI_LOW, CI_HIGH = "index_name", "cultural_index", "estimate", "conf_low", "conf_high"
SIGNAL, CONTRAST = "facet_label", "contrast_label"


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
                          color="0.1", linewidth=0.8, pad_pts=0.22, halo_pts=0.36,
                          notch_pts=4.4):
    """On the culture strip only: a rectangle outlining the strip from low to
    high and a notch (downward triangle, `notch_pts` wide and tall) at the
    mean, centred on the top side so its tip reaches `notch_pts` / 2 into the
    box. An end outside the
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
        ax.plot([m], [0], marker="v", transform=top, zorder=6, markersize=notch_pts,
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
                    # attach at the label's inner side, mid-height: the default
                    # (towards the label's centre, clipped by a padded box around it) lands
                    # above or below the text for steep connectors, so they
                    # seem to point at the neighbouring label
                    arrowprops=dict(arrowstyle="-", color=color, lw=0.3, alpha=0.7 * alpha,
                                    relpos=(0 if pos == "end" else 1, 0.5), patchA=None,
                                    shrinkA=0.7, shrinkB=0.7))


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


def _aligned_sign(sign, signs, metrics):
    """Right-align a sign against the widest sign of its group (measured), so
    the colons that follow line up."""
    glyph = minus(sign)
    widest = max(metrics.w(minus(s)) for s in signs)
    return metrics.pad(widest - metrics.w(glyph)) + glyph


def _line_indent(metrics=None):
    """Leading spaces that clear the redrawn sample line."""
    span = _EM_LINE + _EM_LINE_GAP
    if metrics is None:
        return " " * round(span / _EM_PER_SPACE)
    return metrics.pad(span * metrics.em)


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
    color = color_of[grp]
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


def _stack_columns(columns):
    """Horizontal legend: matplotlib fills columns first, so pad every column
    to the same height with blanks and concatenate them."""
    blank = Line2D([], [], linestyle="none")
    nrows = max(len(col) for col in columns)
    rows = [row for col in columns for row in col + [(blank, "", None)] * (nrows - len(col))]
    handles, texts, colors = zip(*rows)
    return list(handles), list(texts), list(colors)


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
    """x-axis label per dimension: both poles with an arrow (``bipolar``,
    `CulturalDimension.pole_axis`), else the axis label given in the data
    (broken before its parenthesis), else the dimension name."""
    if bipolar or "x_axis" not in df:
        return {d.label: d.pole_axis if bipolar else d.label for d in CULTURAL_DIMENSIONS.values()}
    return {name: str(label).replace(" (", "\n(", 1)
            for name, label in zip(df[PANEL], df["x_axis"])}


def _check_options(values_to_show, x_reference, x_reference_style, culture_colors):
    choices = {"values_to_show": (values_to_show, VALUES_TO_SHOW)}
    if x_reference:     # the style is only used when the range is drawn
        choices["sd_range_style"] = (x_reference_style, X_REFERENCE_STYLES)
    for name, (value, allowed) in choices.items():
        if value not in allowed:
            raise ValueError(f"{name} must be one of {allowed}, got {value!r}")
    if x_reference and x_reference_style in ("strip", "box") and not culture_colors:
        raise ValueError(f"sd_range_style={x_reference_style!r} draws on the culture "
                         "strip: pass show_culture_colors=True (--show-culture-colors)")


def _group_alphas(signal_order) -> dict:
    """{signal: opacity} ramping down with its position in its group: the first
    is opaque and the last at `GROUP_ALPHA_MIN` (three signals: 1.0 / 0.7 / 0.4;
    two: 1.0 / 0.4), so every group uses the full range."""
    alpha_of = {}
    for signals in SIGNAL_GROUPS.values():
        n = len(signals)
        spread = (1.0 - GROUP_ALPHA_MIN) / (n - 1) if n > 1 else 0.0
        for i, signal in enumerate(signals):
            alpha_of[signal] = max(1.0 - spread * i, GROUP_ALPHA_MIN)
    for signal in signal_order:
        alpha_of.setdefault(signal, 1.0)
    return alpha_of


def plot_figure3(df, *, values_to_show="all", level_labels=False, bipolar=True,
                 nonsignificant_alpha=0.1, show_random=True, show_culture_colors=True,
                 x_reference=None, sd_range_style="box", culture_strip_height=None,
                 font_scale=1.0):
    """Figure 3 from `libs.effects.load_fig3` data; the defaults draw the paper figure.

    ``values_to_show``: "all" contrasts, or only where the signal is present
    ("positive") or absent ("negative"). ``level_labels`` names the plotted
    level in the legend (only with "positive"). ``bipolar`` labels each x-axis
    with both poles. ``nonsignificant_alpha``: opacity of a non-significant
    line, band and ID (0 hides them). ``show_random``: dashed line at 0.5.
    ``show_culture_colors``: the culture strip under each x-axis.
    ``x_reference`` (``{dimension label: {"low", "mean", "high"}}``,
    `libs.effects.respondent_sd_range`) marks the respondent mean -/+ 1 SD in
    ``sd_range_style``. ``font_scale`` multiplies every font size of the style.
    Returns the figure.
    """
    culture_colors = CULTURE_PALETTE if show_culture_colors else None
    _check_options(values_to_show, x_reference, sd_range_style, culture_colors)
    if not culture_strip_height:   # taller with the range on it
        culture_strip_height = 3.6 if x_reference and sd_range_style in ("strip", "box") else 2.2
    # the legend names every contrast once more than one per signal is drawn
    group_labels = (SIGNAL_LABELS_WITH_LEVEL if level_labels and values_to_show == "positive"
                    else SIGNAL_LABELS)
    titles = {d.label: f"{d.panel[0]}) {d.label}" for d in CULTURAL_DIMENSIONS.values()}
    x_label = figure3_xlabels(df, bipolar)
    df = df.copy()

    # --- font sizes: the style's (`paper.mplstyle`), scaled by one knob ------
    title_fs = fontsize("axes.titlesize", font_scale)
    label_fs = fontsize("axes.labelsize", font_scale)
    tick_fs = fontsize("xtick.labelsize", font_scale)
    legend_fs = fontsize("legend.fontsize", font_scale)
    id_fs = 0.9 * fontsize("legend.fontsize") * font_scale

    # --- positive contrasts and significance --------------------------------
    df["_is_positive"] = df[CONTRAST].map(is_positive_contrast)
    df["_sig"] = df["_significant"].astype(bool)   # only fades lines; never filters them
    if values_to_show == "positive":
        df = df[df["_is_positive"]]
    elif values_to_show == "negative":
        df = df[~df["_is_positive"]]
    if df.empty:
        raise ValueError("No rows to plot after applying `values_to_show` filter.")

    # --- color, line style and opacity per line ------------------------------
    panel_order = list(dict.fromkeys(df[PANEL]))
    signal_order = list(dict.fromkeys(df[SIGNAL]))
    color_of = {s: GROUP_COLORS[g] for g, signals in SIGNAL_GROUPS.items() for s in signals}
    alpha_of = _group_alphas(signal_order)

    def linestyle_for(signal, contrast):
        return SUFFIX_LINESTYLES.get(contrast_suffix(contrast), "-")

    def alpha_for(signal, is_positive):
        return alpha_of.get(signal, 1.0)

    # --- one ID per drawn line ----------------------------------------------
    # A signal drawn as a single line keeps its bare ID (R1); a signal drawn as
    # several lines gets signed IDs (R1+/R1-, A1++/A1+/A1-/A1--).
    contrasts_of, positive_of = {}, {}
    for (signal, contrast), g in df.groupby([SIGNAL, CONTRAST], sort=False):
        contrasts_of.setdefault(signal, []).append(contrast)
        positive_of[(signal, contrast)] = bool(g["_is_positive"].iloc[0])
    line_id_of = {}
    for signal, contrasts in contrasts_of.items():
        base = SIGNAL_IDS.get(signal)
        if base:
            for contrast in contrasts:
                line_id_of[(signal, contrast)] = (
                    base + minus(contrast_suffix(contrast)) if len(contrasts) > 1 else base)

    # --- one panel per dimension ----------------------------------------------
    fig, axarr = plt.subplots(1, len(panel_order), figsize=FIGSIZE, sharey=True, squeeze=False)
    for ax, panel in zip(axarr[0], panel_order):
        sub = df[df[PANEL] == panel]
        anchors = {}  # line ID -> (x, y, color, is_sig, rank) of its label

        # lines and CI bands, one per (signal, contrast)
        for (signal, contrast), g in sub.groupby([SIGNAL, CONTRAST], sort=False):
            g = g.sort_values(X)
            is_positive = bool(g["_is_positive"].iloc[0])
            is_sig = bool(g["_sig"].iloc[0])
            color = color_of[signal]
            alpha = alpha_for(signal, is_positive) if is_sig else nonsignificant_alpha

            # label anchor: a shared ID prefers a significant, then positive,
            # then the most extreme line
            lid = line_id_of.get((signal, contrast))
            if lid:
                row = g.iloc[-1]
                rank = (is_sig, is_positive, abs(row[Y]))
                prev = anchors.get(lid)
                if prev is None or rank > prev[4]:
                    anchors[lid] = (row[X], row[Y], color, is_sig, rank)

            ax.plot(g[X], g[Y], color=color, alpha=alpha, linewidth=LINEWIDTH,
                    linestyle=linestyle_for(signal, contrast),
                    zorder=(3 if is_positive else 2) - (0 if is_sig else 1.5))
            ax.fill_between(g[X], g[CI_LOW], g[CI_HIGH], color=color,
                            alpha=CI_ALPHA * alpha,   # tracks its line
                            linewidth=0, zorder=1)

        # reference line and the respondent range inside the plot
        if show_random:
            ax.axhline(0.5, color=RANDOM_COLOR, linewidth=0.4, linestyle=(0, (5, 3)), zorder=0)
        ref = (x_reference or {}).get(panel)
        if ref is not None and sd_range_style == "brackets":
            _draw_x_reference_brackets(ax, ref, 0.85 * tick_fs)
        elif ref is not None and sd_range_style == "shade":
            _draw_x_reference_shade(ax, ref, 0.85 * tick_fs)

        # titles, labels, spines
        ax.set_title(titles.get(panel, panel), fontsize=title_fs, fontweight="bold", pad=3.6)
        ax.set_xlabel(x_label.get(panel, ""), fontsize=label_fs)
        center_arrows(ax.xaxis.label)
        ax.tick_params(labelsize=tick_fs)
        ax.xaxis.set_major_locator(MultipleLocator(1))   # a tick per SD
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        # culture strip and the respondent range on it
        if culture_colors:
            _draw_culture_strip(ax, culture_colors, culture_strip_height,
                                vmin=sub[X].min(), vmax=sub[X].max())
        if ref is not None and sd_range_style == "strip":
            _draw_x_reference_strip(ax, ref, culture_strip_height)
        elif ref is not None and sd_range_style == "box":
            _draw_x_reference_box(ax, ref, culture_strip_height)

        if anchors:
            _annotate_line_ids(ax, anchors, "end", id_fs, nonsignificant_alpha)
    axarr[0, 0].set_ylabel(Y_LABEL, fontsize=label_fs)

    # --- legend: one column per signal group, above the panels ---------------
    line_legend = dict(contrasts_of=contrasts_of, line_id_of=line_id_of,
                       positive_of=positive_of, intensity_labels=CONTRAST_DISPLAY_LABELS,
                       alpha_for=alpha_for)
    metrics = _LegendMetrics(fig, legend_fs)   # text widths, for exact padding
    columns = _supergroup_legend_columns(
        SIGNAL_GROUPS, color_of, linestyle_for, group_labels, SIGNAL_IDS, line_legend,
        GROUP_ID_PREFIX, metrics, indent="")
    legend_handles, legend_texts, legend_colors = _stack_columns(columns)
    leg = fig.legend(legend_handles, legend_texts, loc="upper center", bbox_to_anchor=(0.5, 1.0),
                     ncol=len(columns), columnspacing=2.5, labelspacing=0.5, frameon=False,
                     handlelength=_LEGEND_HANDLELENGTH, handletextpad=_LEGEND_HANDLETEXTPAD,
                     fontsize=legend_fs, title=None)
    _color_legend_texts(leg, legend_colors)
    _resize_legend_lines(leg, legend_fs)

    # make room for the legend, measured once rendered: a band above the panels
    needed = _rendered_height_inches(fig, leg) + 0.09
    fig.set_figheight(FIGSIZE[1] + needed)
    fig.tight_layout(rect=(0, 0, 1, 1 - needed / (FIGSIZE[1] + needed)))

    # key to the respondent range on the culture strip: in the first legend
    # column, its bottom level with the legend's last row
    if x_reference is not None and sd_range_style in ("strip", "box"):
        texts = leg.get_texts()
        first_row = next(t for t in texts[:len(texts) // len(columns)] if t.get_text().strip())
        last_row = [t for t in texts if t.get_text().strip()][-1]
        _draw_x_reference_key(fig, first_row, last_row, culture_colors, sd_range_style,
                              culture_strip_height, legend_fs)
    return fig
