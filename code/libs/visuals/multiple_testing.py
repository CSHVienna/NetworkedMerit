"""Figure 3 summaries, one cell per line (R1+ ... A3--) and cultural dimension:

* `plot_pvalue_grid`: the p-value of each interaction before and after the
  Benjamini-Hochberg correction;
* `plot_figure3_summary`: how much each line changes along each dimension.

Both share one layout (`_grouped_grid`): rows grouped as in the Figure 3
legend, a tinted band per signal group, a header per signal ("R1: Broker
advantage"), and columns headed by the dimension and its poles.
"""

import matplotlib.pyplot as plt
import matplotlib.transforms as transforms
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, Normalize, to_rgb
from matplotlib.patches import Patch

from libs.effects.contrasts import line_tree
from libs.utils.constants import (ALPHA, CONTRAST_DISPLAY_LABELS, CULTURAL_DIMENSIONS, GRID_COLOR,
                                  GROUP_COLORS, INK_COLOR, MUTED_COLOR, SIGNAL_LABELS, TEXT_COLOR)
from libs.visuals.style import FIG_WIDTH, center_arrows, fontsize, minus, tint

DIMENSIONS = [d.label for d in CULTURAL_DIMENSIONS.values()]
# Row heights (in cell rows): group band, signal header, gap before a group.
_GROUP_H, _SIGNAL_H, _GROUP_GAP = 1.1, 0.95, 0.45
_LABEL_W = 0.43   # width of the row labels, as a fraction of the cell grid


def _fmt_p(v: float) -> str:
    return "<.001" if v < .001 else f"{v:.3f}".lstrip("0")


def _ink(rgb) -> str:
    """Text color that reads on ``rgb``: white on dark cells, else the main ink."""
    r, g, b = to_rgb(rgb)
    return "white" if 0.299 * r + 0.587 * g + 0.114 * b < 0.55 else INK_COLOR


def _grouped_grid(header_lines: dict[str, list[tuple[str, dict]]], tree: dict | None = None):
    """Figure with the shared layout and no cells yet.

    ``header_lines``: per dimension (column, in `DIMENSIONS` order), the lines
    of its header from the bottom up, as (text, text properties). ``tree``:
    ``{group: {signal: {line ID: contrast}}}`` (default `line_tree`). Returns
    (fig, ax, rows): ``rows`` lists (y, line ID) of the cell rows; a cell
    spans [j, j + 1] x [y, y + 1] in data units.
    """
    tree = tree or line_tree()
    bands, headers, rows, y = [], [], [], 0.0
    for k, (group, signals) in enumerate(tree.items()):
        y += _GROUP_GAP if k else 0
        bands.append((y, group))
        y += _GROUP_H
        for signal, lines in signals.items():
            headers.append((y, group, signal, next(iter(lines)).rstrip("+-")))
            y += _SIGNAL_H
            for line, contrast in lines.items():
                rows.append((y, line, contrast))
                y += 1

    height = 0.215 * y + 1.6
    fig, ax = plt.subplots(figsize=(FIG_WIDTH["full"], height))   # printed size
    fig.subplots_adjust(left=0.31, right=0.995, top=1 - 0.5 / height, bottom=0.02)
    fs = fontsize("xtick.labelsize")
    label_x = transforms.blended_transform_factory(ax.transAxes, ax.transData)

    for yy, group in bands:   # group: tinted band across labels and cells, name on it
        color = GROUP_COLORS[group]
        ax.add_patch(plt.Rectangle((-_LABEL_W, yy + .08), 1 + _LABEL_W, _GROUP_H - .16,
                                   transform=label_x, fc=tint(color, 0.14), ec="none", clip_on=False))
        ax.text(-_LABEL_W + .01, yy + _GROUP_H / 2, group, transform=label_x, ha="left",
                va="center", color=color, fontsize=fontsize("axes.titlesize"), fontweight="bold")
    for yy, group, signal, sid in headers:
        ax.text(-0.015, yy + _SIGNAL_H / 2 + .05, f"{sid}: {SIGNAL_LABELS.get(signal, signal)}",
                transform=label_x, ha="right", va="center", color=GROUP_COLORS[group],
                fontsize=fs, fontweight="bold")
    for yy, line, contrast in rows:
        ax.text(-0.015, yy + .5, f"{CONTRAST_DISPLAY_LABELS.get(contrast, contrast)}   {minus(line)}",
                transform=label_x, ha="right", va="center", fontsize=fs, color=INK_COLOR)

    # column headers, stacked upwards from the top of the grid
    for j, dim in enumerate(DIMENSIONS):
        offset = 2
        for text, kw in header_lines[dim]:
            center_arrows(ax.annotate(text, (j + .5, 1), xycoords=("data", "axes fraction"),
                                      xytext=(0, offset), textcoords="offset points",
                                      ha="center", va="bottom",
                                      **{"fontsize": fs, "color": INK_COLOR, **kw}))
            offset += 1.4 * kw.get("fontsize", fs)

    ax.set(xlim=(0, len(DIMENSIONS)), ylim=(y, 0), xticks=[], yticks=[])
    for spine in ax.spines.values():
        spine.set_visible(False)
    return fig, ax, [(yy, line) for yy, line, _ in rows]


def _dimension_header(dim: str) -> list[tuple[str, dict]]:
    """Header lines of a column, bottom up: its poles, then its name."""
    pole_axis = next(d.pole_axis for d in CULTURAL_DIMENSIONS.values() if d.label == dim)
    return [(pole_axis, {}), (dim, dict(fontsize=fontsize("axes.titlesize"), fontweight="bold"))]


def _cell(ax, j, y, text, fc, ink):
    ax.add_patch(plt.Rectangle((j, y), 1, 1, fc=fc, ec=GRID_COLOR, lw=0.6))
    ax.text(j + .5, y + .5, text, ha="center", va="center",
            fontsize=fontsize("xtick.labelsize", 0.95), color=ink)


# ---------------------------------------------------------------------------
# p-values before and after BH
# ---------------------------------------------------------------------------
# Cell color per status (`libs.effects.multiple_testing.STATUSES`): greys, so
# they do not compete with the group colors of the rows.
STATUS_COLORS = {"significant": "#4d4d4d", "lost after BH": "#bdbdbd", "not significant": "white"}


def plot_pvalue_grid(df: pd.DataFrame) -> plt.Figure:
    """"uncorrected p / BH p" per line and dimension, shaded by status
    (``df``: `libs.effects.multiple_testing.bh_table` output)."""
    cell = df.set_index(["line", "dimension"])
    fig, ax, rows = _grouped_grid({d: _dimension_header(d) for d in DIMENSIONS})
    for y, line in rows:
        for j, dim in enumerate(DIMENSIONS):
            r = cell.loc[(line, dim)]
            fc = STATUS_COLORS[r["status"]]
            ink = MUTED_COLOR if r["status"] == "not significant" else _ink(fc)
            _cell(ax, j, y, f"{_fmt_p(r['p'])} / {_fmt_p(r['p_bh'])}", fc, ink)
    ax.legend(handles=[Patch(fc=c, ec=GRID_COLOR, label=s) for s, c in STATUS_COLORS.items()],
              loc="upper center", bbox_to_anchor=(.5, 0), ncol=3, frameon=False,
              title=f"Cell: uncorrected p / Benjamini–Hochberg-adjusted p (α = {ALPHA})",
              fontsize=fontsize("legend.fontsize"), title_fontsize=fontsize("legend.fontsize"))
    return fig


# ---------------------------------------------------------------------------
# Summary of Figure 3: how much each line changes along each dimension
# ---------------------------------------------------------------------------
# Diverging "temperature" scale of the change: cold blue (lower) -> warm red
# (higher), from ColorBrewer RdBu. The light centre is cut out, so even a small
# significant change is visibly tinted and stands apart from the
# non-significant cells (white, muted text).
COLD, WARM = ("#2166ac", "#4393c3", "#92c5de"), ("#f4a582", "#d6604d", "#b2182b")
CHANGE_CMAP = LinearSegmentedColormap.from_list(
    "change", list(zip((0, .25, .499, .501, .75, 1), (*COLD, *WARM))))
LOST_MARK = "†"   # significant before BH only


def _fmt_change(delta: float) -> str:
    """Change in probability as signed percentage points with an arrow ("▲ +6.3");
    no arrow when it rounds to 0.0."""
    pp = round(100 * delta, 1)
    if pp == 0:
        return "0.0"
    return minus(f"{'▲' if pp > 0 else '▼'} {pp:+.1f}")


def plot_figure3_summary(df: pd.DataFrame, range_label: str, vmax: float | None = None,
                         use_bh: bool = False, alpha: float = ALPHA) -> plt.Figure:
    """Where each Figure 3 line changes with culture, in which direction and by how much.

    One cell per line and dimension: the change in predicted probability
    between the two index values of ``df`` (``range_label``, e.g. the
    respondent mean -/+ 1 SD), in percentage points, with an arrow. Colored on
    a cold (lower) to warm (higher) scale where the interaction is significant
    (``df.significant``: p < ``alpha``, BH-adjusted with ``use_bh``), with
    `LOST_MARK` where it does not survive BH (``df.lost_after_bh``); white with
    muted text where it is not significant. Columns are headed by the
    dimension, its poles and the two index values. ``vmax`` (a probability)
    fixes the color scale, e.g. to share it between figures; default: the
    largest change in ``df``.

    ``df``: `libs.effects.moderation.moderation_summary` output.
    """
    cell = df.set_index(["line", "dimension"])
    vmax = vmax or df["delta"].abs().max()
    norm = Normalize(-100 * vmax, 100 * vmax)
    fs = fontsize("xtick.labelsize")

    headers = {}
    for dim in DIMENSIONS:
        d = df[df["dimension"] == dim]
        values = minus(f"{d['x_low'].iloc[0]:.2f} → {d['x_high'].iloc[0]:.2f}")
        headers[dim] = [(values, dict(color=TEXT_COLOR, fontsize=0.9 * fs)), *_dimension_header(dim)]
    fig, ax, rows = _grouped_grid(headers)

    for y, line in rows:
        for j, dim in enumerate(DIMENSIONS):
            r = cell.loc[(line, dim)]
            text = _fmt_change(r["delta"])
            if r["significant"]:
                fc = CHANGE_CMAP(norm(100 * r["delta"]))
                ink = _ink(fc)
                text += LOST_MARK if r["lost_after_bh"] else ""
            else:
                fc, ink = "white", MUTED_COLOR
            _cell(ax, j, y, text, fc, ink)

    # color bar with the scale and what the marks mean
    sm = plt.cm.ScalarMappable(norm=norm, cmap=CHANGE_CMAP)
    cbar = fig.colorbar(sm, ax=ax, orientation="horizontal", fraction=0.02, pad=0.015,
                        aspect=45, shrink=0.7)
    cbar.outline.set_visible(False)
    cbar.ax.tick_params(labelsize=0.9 * fs, length=2)
    test = "BH-adjusted p" if use_bh else "p"
    note = f"white: not significant ({test} ≥ {str(alpha).lstrip('0')})"
    if not use_bh:
        note += f";  {LOST_MARK} not significant after BH"
    cbar.set_label(f"Change in predicted probability of selection (percentage points), {range_label}\n"
                   f"▲ higher / ▼ lower toward the right pole;  {note}", fontsize=0.95 * fs)
    return fig
