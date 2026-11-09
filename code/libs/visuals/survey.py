"""Matplotlib figures for survey descriptives.

Every function takes percentages that are already aggregated and ordered
(see `libs.survey.descriptives`) and returns the Figure, so the same plots
work for any data source. Residual answers ("Others", "Prefer not to answer",
...) are drawn in grey or faded; "No answer" and "Do not know" are hatched
(``\\\\\\`` and ``///``, see `HATCHES`) so they never read as a point on the scale.

* `stacked_hbar`  - 100% stacked bars, one per item (Likert matrices).
* `bars`          - one bar per answer (single color or diverging scale).
* `grouped_bars`  - one bar per answer and group (e.g. respondents vs targeted).
* `mobility_bars` / `mobility_butterfly` - per country, respondents who left
  vs arrived (SD3 vs SD4), as vertical or back-to-back horizontal bars.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, to_hex, to_rgba

from libs.survey.descriptives import RESIDUALS

MAIN_COLOR = "#4878a8"
COMPARE_COLOR = "#d1854f"
RESIDUAL_COLOR = "#e8e8e6"
RESIDUAL_ALPHA = 0.45
GRID_COLOR = "#dddddd"
TEXT_COLOR = "#444444"
# Negative pole -> neutral -> positive pole (CVD-checked for 5 levels).
DIVERGING_COLORS = ("#5a3d1e", "#a86f2f", "#cfcfcf", "#6fbd5c", "#1f7a1f")
# Non-answers: hatched on white, the same in every plot.
HATCHES = {"No answer": "\\\\\\", "Do not know": "///"}
HATCH_COLOR = "#8c8c8c"
# Mobility: arrived from abroad in the respondents blue, left country of birth
# in an opaque tint of it (MAIN_COLOR mixed 50% with white).
LEFT_COLOR, ARRIVED_COLOR = "#a4bcd4", MAIN_COLOR


def _bar(draw, *args, answer, color, linewidth, face=None, **kwargs):
    """``ax.bar`` / ``ax.barh`` (``draw``) for one answer.

    Answers in `HATCHES` get their hatch on ``face`` (default white). The hatch
    takes the edge color, so the white outline that separates bars is drawn
    as a second, unfilled layer on top.
    """
    hatch = HATCHES.get(answer)
    if hatch is None:
        return draw(*args, color=color, edgecolor="white", linewidth=linewidth, **kwargs)
    kwargs.pop("alpha", None)                 # fading would also fade the hatch
    bars = draw(*args, color=face or "white", edgecolor=HATCH_COLOR, hatch=hatch,
                linewidth=0, **kwargs)
    kwargs.pop("label", None)
    draw(*args, fill=False, edgecolor="white", linewidth=linewidth, **kwargs)
    return bars


def _diverging(n: int) -> list[str]:
    """``n`` colors along the diverging palette (the palette itself for 5)."""
    if n == len(DIVERGING_COLORS):
        return list(DIVERGING_COLORS)
    cmap = LinearSegmentedColormap.from_list("impact", DIVERGING_COLORS)
    return [to_hex(cmap(i / max(n - 1, 1))) for i in range(n)]


def _wrap(labels, width: int) -> list[str]:
    return ["\n".join(textwrap.wrap(str(s), width, break_long_words=False)) or str(s)
            for s in labels]


def _style(ax, grid: str) -> None:
    """Shared look: no top/right spines, light grid behind the bars."""
    ax.spines[["top", "right"]].set_visible(False)
    getattr(ax, f"{grid}axis").grid(True, color=GRID_COLOR, linewidth=0.8)
    ax.set_axisbelow(True)


def _category_ticks(ax, labels, wrap: int, rotate_above: int = 8) -> None:
    """x tick labels: wrapped when few, rotated when many."""
    ax.set_xticks(range(len(labels)))
    if len(labels) > rotate_above:
        ax.set_xticklabels(labels, rotation=45, ha="right",
                           fontsize=8 if len(labels) > 20 else 9)
    else:
        ax.set_xticklabels(_wrap(labels, wrap))
    ax.tick_params(axis="x", length=0)


def _title(ax, title: str | None, width: int) -> None:
    if title:
        ax.set_title("\n".join(textwrap.wrap(title, width)))


def stacked_hbar(pct: pd.DataFrame, *, title: str | None = None,
                 residuals=RESIDUALS, sort: bool = True, wrap: int = 55,
                 legend_ncol: int = 3) -> plt.Figure:
    """100% stacked horizontal bars: rows of ``pct`` are items, columns answers.

    Columns must run from the negative to the positive pole, residual answers
    last (grey). With ``sort``, items are ordered by their net balance (share of
    the positive half of the scale minus the negative half): most negatively
    perceived on top, most positively at the bottom.
    """
    main = [c for c in pct.columns if c not in residuals]
    if sort and len(main) > 1:
        half = len(main) // 2   # 5-point scale: 2 negative, (neutral), 2 positive
        net = pct[main[-half:]].sum(axis=1) - pct[main[:half]].sum(axis=1)
        pct = pct.loc[net.sort_values(ascending=False).index]  # barh draws row 0 at the bottom
    colors = dict(zip(main, _diverging(len(main))))

    single = len(pct) == 1
    fig, ax = plt.subplots(figsize=(11, 1.4 if single else 0.45 * len(pct) + 1.6))
    left = pd.Series(0.0, index=pct.index)
    for answer in pct.columns:
        _bar(ax.barh, range(len(pct)), pct[answer], left=left, height=0.72,
             answer=answer, color=colors.get(answer, RESIDUAL_COLOR),
             linewidth=1.2, label=answer)
        left += pct[answer]

    # a single-item question needs no item label: the title names it
    ax.set_yticks([] if single else range(len(pct)))
    if not single:
        ax.set_yticklabels(_wrap(pct.index, wrap))
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels([f"{t}%" for t in (0, 25, 50, 75, 100)])
    _style(ax, "x")
    ax.spines["left"].set_visible(False)
    _title(ax, title, 80)
    fig.tight_layout()
    # below the whole figure (not the axes), so it never overlaps the ticks
    fig.legend(*ax.get_legend_handles_labels(), loc="upper center",
               bbox_to_anchor=(0.5, 0), ncol=legend_ncol, frameon=False)
    return fig


def bars(pct: pd.Series, *, title: str | None = None, residuals=RESIDUALS,
         diverging: bool = False, ylabel: str = "Percentage of responses",
         wrap: int = 14, annotate_max: int = 30) -> plt.Figure:
    """One bar per answer (in the given order); residual answers in grey.

    ``diverging`` colors the answers along the negative -> positive palette
    (ordered scales); otherwise they share one color. Bars are labelled with
    their percentage when there are at most ``annotate_max`` of them.
    """
    n = len(pct)
    main = [c for c in pct.index if c not in residuals]
    palette = dict(zip(main, _diverging(len(main)) if diverging
                       else [MAIN_COLOR] * len(main)))
    colors = [palette.get(c, RESIDUAL_COLOR) for c in pct.index]

    fig, ax = plt.subplots(figsize=(min(1.3 * n + 1.5, 16), 4.5))
    for x, (answer, v, color) in enumerate(zip(pct.index, pct, colors)):
        _bar(ax.bar, x, v, answer=answer, color=color, width=0.72, linewidth=1.2)
    if n <= annotate_max:
        for x, v in enumerate(pct):
            ax.annotate(f"{v:.1f}%", (x, v), ha="center", va="bottom",
                        fontsize=9 if n <= 10 else 7, color=TEXT_COLOR,
                        xytext=(0, 2), textcoords="offset points")
    _category_ticks(ax, list(pct.index), wrap)
    ax.set_ylabel(ylabel)
    _style(ax, "y")
    _title(ax, title, 60)
    fig.tight_layout()
    return fig


def grouped_bars(pct: pd.DataFrame, *, title: str | None = None,
                 residuals=RESIDUALS, colors=(MAIN_COLOR, COMPARE_COLOR),
                 ylabel: str = "Percentage", note: str | None = None,
                 wrap: int = 14) -> plt.Figure:
    """Side-by-side bars: rows of ``pct`` are answers, columns the groups
    (column names become the legend). Residual answers are faded; ``note`` is
    printed in a box at the top centre (e.g. a divergence measure).
    """
    n, k = pct.shape
    width = 0.76 / k
    fig, ax = plt.subplots(figsize=(min(1.6 * n + 2, 16), 4.8))
    alphas = [RESIDUAL_ALPHA if c in residuals else 1.0 for c in pct.index]
    for j, (group, color) in enumerate(zip(pct.columns, colors)):
        offset = (j - (k - 1) / 2) * width
        for x, (answer, v, alpha) in enumerate(zip(pct.index, pct[group], alphas)):
            # hatched non-answers keep their group's color (faded) underneath
            _bar(ax.bar, x + offset, v, answer=answer, color=color, alpha=alpha,
                 width=width, linewidth=0.8, face=to_rgba(color, RESIDUAL_ALPHA))
            if v > 0:
                ax.annotate(f"{v:.1f}", (x + offset, v), ha="center", va="bottom",
                            fontsize=7.5, color=TEXT_COLOR, xytext=(0, 2),
                            textcoords="offset points")
        ax.bar(0, 0, color=color, label=group)      # legend proxy (opaque)
    _category_ticks(ax, list(pct.index), wrap)
    ax.set_ylabel(ylabel)
    _style(ax, "y")
    _title(ax, title, 70)
    ax.legend(frameon=False, loc="upper right")
    if note:
        ax.text(0.5, 0.97, note, transform=ax.transAxes, ha="center", va="top",
                fontsize=8.5, color="#333333",
                bbox=dict(facecolor="white", alpha=0.85, edgecolor="#cccccc",
                          boxstyle="round,pad=0.4"))
    fig.tight_layout()
    return fig


def _mobility_rows(mob: pd.DataFrame, top: int | None, others: bool):
    """Left, arrived and net per country, by ascending net.

    Keeps the ``top`` countries with most movers (left + arrived); with
    ``others`` the rest are summed into an "Others" row placed first, drawn in
    the same colors as the countries.
    """
    mob = mob.set_index("country")
    out, arr = mob["left_country_of_birth"], mob["arrived_from_abroad"]
    keep = (out + arr).sort_values(ascending=False).index[:top]
    net = (arr - out)[keep].sort_values()
    rest = out.index.difference(keep)
    out, arr = out[net.index], arr[net.index]
    if others and len(rest):
        label = f"Others ({len(rest)} countries)"
        o = mob.loc[rest, "left_country_of_birth"].sum()
        a = mob.loc[rest, "arrived_from_abroad"].sum()
        out = pd.concat([pd.Series({label: o}), out])
        arr = pd.concat([pd.Series({label: a}), arr])
        net = pd.concat([pd.Series({label: a - o}), net])
    return out, arr, net


def _mobility_draw(draw, out, arr, left_color, right_color, **kwargs):
    """Left below / arrived above the zero line (``draw`` = ``ax.bar``/``ax.barh``)."""
    for side, values, color, name in ((-1, out, left_color, "Left country of birth"),
                                      (1, arr, right_color, "Arrived from abroad")):
        for i, v in enumerate(values):
            draw(i, side * v, color=color, edgecolor="white",
                 linewidth=0.8, **kwargs)
        draw(0, 0, color=color, label=name)     # legend proxy (opaque)


def mobility_bars(mob: pd.DataFrame, *, title: str | None = None,
                  top: int | None = 25, others: bool = False,
                  left_color: str = LEFT_COLOR, right_color: str = ARRIVED_COLOR,
                  wrap: int = 14, annotate=()) -> plt.Figure:
    """International mobility as vertical bars, one column per country.

    Same input and selection as `mobility_butterfly`: respondents who arrived
    from abroad go up, those who left their country of birth go down, and a
    diamond marks the net (arrived - left). Countries run from net receivers
    (left) to net senders (right); "Others" (with ``others``) comes last.
    The nets of the countries in ``annotate`` (names as in ``mob``; others
    are ignored) are printed beside their diamond, with an arrow to it.
    """
    out, arr, net = (s[::-1] for s in _mobility_rows(mob, top, others))
    fig, ax = plt.subplots(figsize=(min(0.45 * len(net) + 1.5, 16), 4.8))
    _mobility_draw(ax.bar, out, arr, left_color, right_color, width=0.72)
    ax.axhline(0, color=TEXT_COLOR, linewidth=0.8)
    ax.plot(range(len(net)), net, "D", color=TEXT_COLOR, markersize=4.5,
            markeredgecolor="white", markeredgewidth=0.8,
            label="Net (arrived − left)")
    for i, (country, v) in enumerate(net.items()):
        if country in annotate:
            up = v >= 0   # positives up-right, negatives down-left: off the bars
            ax.annotate(f"{v:+d}", (i, v), xytext=(12, 14) if up else (-12, -14),
                        textcoords="offset points", ha="left" if up else "right",
                        va="bottom" if up else "top", fontsize=8, color=TEXT_COLOR,
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"),
                        arrowprops=dict(arrowstyle="-", color=TEXT_COLOR,
                                        linewidth=0.6, shrinkB=3))
    ax.yaxis.set_major_formatter(lambda v, _: f"{abs(v):.0f}")
    ax.set_ylabel("Respondents")
    _category_ticks(ax, list(net.index), wrap)
    _style(ax, "y")
    ax.spines["bottom"].set_visible(False)
    _title(ax, title, 70)
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    return fig


def mobility_butterfly(mob: pd.DataFrame, *, title: str | None = None,
                       top: int | None = 25, others: bool = False,
                       left_color: str = LEFT_COLOR,
                       right_color: str = ARRIVED_COLOR) -> plt.Figure:
    """Back-to-back bars of international mobility, one row per country.

    ``mob`` has one row per country with columns ``country``,
    ``left_country_of_birth`` (born there, live elsewhere: drawn to the left)
    and ``arrived_from_abroad`` (live there, born elsewhere: to the right), as
    in ``SI_mobility_SD3_birth_vs_SD4_residence_*.csv``. The ``top`` countries
    with most movers (left + arrived) are kept and ordered by their net
    balance (arrived - left): net receivers on top, net senders at the bottom.
    The net is printed at the right margin. With ``others``, the remaining
    countries are summed into an "Others" row at the very bottom, so both
    sides add up to all movers (its net is minus the shown countries' nets).
    """
    out, arr, net = _mobility_rows(mob, top, others)  # barh: row 0 at the bottom
    y = range(len(net))
    fig, ax = plt.subplots(figsize=(8, 0.3 * len(net) + 1.4))
    _mobility_draw(ax.barh, out, arr, left_color, right_color, height=0.72)
    ax.axvline(0, color=TEXT_COLOR, linewidth=0.8)

    lim = max(out.max(), arr.max()) * 1.05
    ax.set_xlim(-lim, lim)
    ax.xaxis.set_major_formatter(lambda v, _: f"{abs(v):.0f}")
    ax.set_xlabel("Respondents")
    ax.set_yticks(y)
    ax.set_yticklabels(net.index, fontsize=8.5)
    ax.tick_params(axis="y", length=0)
    # net balance in a column just outside the axes
    for i, v in enumerate(net):
        ax.annotate(f"{v:+d}", (1, i), xycoords=("axes fraction", "data"),
                    xytext=(6, 0), textcoords="offset points", ha="left",
                    va="center", fontsize=8, color=TEXT_COLOR)
    ax.annotate("net", (1, 1), xycoords="axes fraction", xytext=(6, 2),
                textcoords="offset points", ha="left", va="bottom",
                fontsize=8, color=TEXT_COLOR)
    _style(ax, "x")
    ax.spines["left"].set_visible(False)
    _title(ax, title, 70)
    fig.tight_layout()
    fig.legend(*ax.get_legend_handles_labels(), loc="upper center",
               bbox_to_anchor=(0.5, 0), ncol=2, frameon=False)
    return fig


def save(fig: plt.Figure, stem: str | Path, exts=("pdf",), dpi: int = 300) -> list[Path]:
    """Save ``fig`` as ``<stem>.<ext>`` for every extension and close it."""
    stem = Path(stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    paths = [stem.with_name(f"{stem.name}.{ext.lstrip('.')}") for ext in exts]
    for path in paths:
        fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return paths
