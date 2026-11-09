"""Maps, ranked bars and heatmaps for continuous country values (diverging palette, shared color rule)."""

import math
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

# Brown (low) → neutral → purple (high)
DIVERGING_PALETTE = ["#9D7116", "#E6CF8F", "#E8E7E2", "#C5B7D8", "#523381"]
LOW_COLOR, HIGH_COLOR = "#7A5712", "#523381"
MISSING_COLOR = "#DCDCDC"
FONT = dict(family="Helvetica, Arial, sans-serif", color="#333")


def _color_mapping(values: pd.Series, palette: list[str], vmin=None, vmax=None, vmid=None) -> tuple:
    """Single color rule shared by all plots → (colorscale, vmin, vmax).

    vmin/vmax default to the data range, so the smallest value gets the first palette color and the
    largest the last. If vmid lies inside the range, the middle palette color is pinned to it
    (each side stretched independently); otherwise the palette is spread evenly.
    """
    vmin = values.min() if vmin is None else vmin
    vmax = values.max() if vmax is None else vmax
    n, m = len(palette), (len(palette) - 1) / 2
    if vmid is None or not vmin < vmid < vmax or n % 2 == 0:
        pos = [i / (n - 1) for i in range(n)]
    else:
        p = (vmid - vmin) / (vmax - vmin)
        pos = [p * i / m if i <= m else p + (1 - p) * (i - m) / m for i in range(n)]
    return [[x, c] for x, c in zip(pos, palette)], vmin, vmax


def _choropleth(df, value_col, code_col, name_col, colorscale, vmin, vmax, colorbar) -> go.Choropleth:
    return go.Choropleth(
        locations=df[code_col], z=df[value_col], text=df[name_col],
        colorscale=colorscale, zmin=vmin, zmax=vmax,
        marker_line_color="white", marker_line_width=0.4,
        hovertemplate="%{text}: %{z:.2f}<extra></extra>",
        colorbar=colorbar,
    )


GEO = dict(
    showframe=False, showcoastlines=False, showland=True, landcolor=MISSING_COLOR,
    showcountries=True, countrycolor="white", projection_type="natural earth",
    lataxis_range=[-56, 84],
)


def _save(fig: go.Figure, fn) -> None:
    """Write fig to fn without its title (.html, or .pdf/.png/.svg with kaleido)."""
    fn = Path(fn)
    fn.parent.mkdir(parents=True, exist_ok=True)
    out = go.Figure(fig).update_layout(title=None, margin_t=0)
    out.write_html(fn, include_plotlyjs="cdn") if fn.suffix == ".html" else out.write_image(fn)


def plot_world_map(
    df: pd.DataFrame,
    *,
    value_col: str = "value",
    code_col: str = "country_code",
    name_col: str = "country",
    low_label: str = "",
    high_label: str = "",
    low_desc: str = "",
    high_desc: str = "",
    vmid: float | None = None,
    vmin: float | None = None,
    vmax: float | None = None,
    title: str | None = None,
    palette: list[str] = DIVERGING_PALETTE,
    figsize: tuple[int, int] = (600, 370),
    fn: str | Path | None = None,
    **_,
) -> go.Figure:
    """Diverging world map of df[value_col] by ISO3 df[code_col], with a pole legend below.

    Colors: smallest → first palette color, largest → last; vmid (if given) gets the neutral color.
    figsize is (width, height) in px. fn: save path (.html, or .pdf/.png/.svg with kaleido);
    saved files omit the title (shown only in the returned figure).
    """
    colorscale, vmin, vmax = _color_mapping(df[value_col], palette, vmin, vmax, vmid)
    h = figsize[1]
    y_bar, y_desc = 62 / h, 46 / h  # legend placed in px from the bottom

    fig = go.Figure(_choropleth(
        df, value_col, code_col, name_col, colorscale, vmin, vmax,
        colorbar=dict(
            orientation="h", x=0.5, y=y_bar, xanchor="center", yanchor="middle",
            len=0.22, thickness=14, outlinewidth=0, showticklabels=False,
        ),
    ))
    fig.update_geos(**GEO, domain=dict(x=[0, 1], y=[85 / h, 1]))

    pole = dict(xref="paper", yref="paper", showarrow=False)
    fig.update_layout(
        title=dict(text=title, x=0.5, font=dict(size=14)) if title else None,
        width=figsize[0], height=figsize[1], margin=dict(l=0, r=0, t=30 if title else 0, b=0),
        paper_bgcolor="white", font=FONT,
        annotations=[
            dict(pole, x=0.37, y=y_bar, xanchor="right", yanchor="middle",
                 text=f"<b>{low_label}</b>", font=dict(size=17, color=LOW_COLOR)),
            dict(pole, x=0.63, y=y_bar, xanchor="left", yanchor="middle",
                 text=f"<b>{high_label}</b>", font=dict(size=17, color=HIGH_COLOR)),
            dict(pole, x=0.37, y=y_desc, xanchor="right", yanchor="top", align="right",
                 text=low_desc, font=dict(size=11)),
            dict(pole, x=0.63, y=y_desc, xanchor="left", yanchor="top", align="left",
                 text=high_desc, font=dict(size=11)),
        ],
    )

    if fn is not None:
        _save(fig, fn)
    return fig


GUIDE_LINE = dict(color="#C8C8C8", width=0.7, dash="dot")


def _bar_x_doms(ncols: int, label_w: float, gap: float = 0.02) -> list[tuple[float, float]]:
    """x domains (paper) of ncols bar columns, each leaving label_w (paper) for country names."""
    col_w = 1 / ncols
    return [(j * col_w + label_w, (j + 1) * col_w - gap) for j in range(ncols)]


def _label_width(names: pd.Series, label_size: float, W: float, label_chars: int | None = None) -> float:
    """Paper width for country labels: longest name (or label_chars) at ~0.55 em per char."""
    return ((label_chars or names.str.len().max()) * 0.55 * label_size + 10) / W


def _add_ranked_bars(fig, df, value_col, name_col, colorscale, vmin, vmax, *,
                     y_dom, x_doms, label_size, tick_size, width_px, xlim=None, guides=True,
                     trim=False, values=False, value_fmt=".2f") -> tuple:
    """Add df sorted high→low as horizontal bars split over len(x_doms) columns, one color range
    (vmin→vmax). xlim fixes the x range (default: data range incl. 0, padded).
    trim: each column only spans its own values (and 0); column widths are proportional to their
    spans, so one unit has the same length in every column and no space is left empty.
    guides: thin dotted grey line from each country name to its bar.
    values: print each value just outside its bar end (room is reserved so text never clips).
    Returns (rank-range title of each column, x domains used)."""
    d = df.sort_values(value_col, ascending=False).reset_index(drop=True)
    ncols = len(x_doms)
    k = math.ceil(len(d) / ncols)
    parts = [d.iloc[i * k:(i + 1) * k] for i in range(ncols)]
    if xlim is None:
        lo, hi = min(0, d[value_col].min()), max(0, d[value_col].max())
        pad = 0.05 * (hi - lo)
        xlim = (lo - pad, hi + pad)

    # text width (px) of the widest value label; 0 when values are off
    value_size = max(label_size - 1, 7)
    widest = max((format(v, value_fmt) for v in d[value_col]), key=len)
    text_px = (len(widest) * 0.55 * value_size + 6) if values else 0

    if trim:
        pad = 0.03 * (xlim[1] - xlim[0])
        sides = [(p[value_col].min() < 0, p[value_col].max() > 0) for p in parts]
        xlims = [(min(0, p[value_col].min()) - (pad if neg else 0), max(0, p[value_col].max()) + (pad if pos else 0))
                 for p, (neg, pos) in zip(parts, sides)]
        label_w, gap = x_doms[0][0], 1 - x_doms[-1][1]
        bar_px = sum(x1 - x0 for x0, x1 in x_doms) * width_px
        scale = (bar_px - text_px * sum(neg + pos for neg, pos in sides)) / sum(hi - lo for lo, hi in xlims)
        text_u = text_px / scale  # text width in data units
        xlims = [(lo - text_u * neg, hi + text_u * pos) for (lo, hi), (neg, pos) in zip(xlims, sides)]
        x, x_doms = 0.0, []
        for lo, hi in xlims:  # same px per unit in every column
            x_doms.append((x + label_w, min(1.0, x + label_w + (hi - lo) * scale / width_px)))
            x = x_doms[-1][1] + gap
    else:
        scale = ((x_doms[0][1] - x_doms[0][0]) * width_px - 2 * text_px) / (xlim[1] - xlim[0])
        text_u = text_px / scale
        xlims = [(xlim[0] - text_u * values, xlim[1] + text_u * values)] * ncols

    axis_y = dict(domain=list(y_dom), autorange=False, range=[k - 0.5, -0.5],  # reversed, no padding
                  tickfont=dict(size=label_size), ticks="", showgrid=False)
    axis_x = dict(zeroline=True, zerolinecolor="#999", showgrid=False, tickfont=dict(size=tick_size))
    ranks = []
    for i, (x_dom, part, (x_lo, x_hi)) in enumerate(zip(x_doms, parts, xlims)):
        sfx = "" if i == 0 else str(i + 1)
        if guides:  # one trace per column; None breaks the line between countries
            xs, ys = [], []
            for name, v in zip(part[name_col], part[value_col]):
                end = v - text_u if v < 0 else 0  # stop before the value label of negative bars
                if end > x_lo:
                    xs += [x_lo, end, None]; ys += [name, name, None]
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=GUIDE_LINE, hoverinfo="skip",
                                     showlegend=False, xaxis=f"x{sfx}", yaxis=f"y{sfx}"))
        fig.add_trace(go.Bar(
            x=part[value_col], y=part[name_col], orientation="h", xaxis=f"x{sfx}", yaxis=f"y{sfx}",
            marker=dict(color=part[value_col], colorscale=colorscale, cmin=vmin, cmax=vmax),
            hovertemplate="%{y}: %{x:.2f}<extra></extra>", showlegend=False,
            **(dict(texttemplate=f"%{{x:{value_fmt}}}", textposition="outside", cliponaxis=False,
                    constraintext="none", textfont=dict(size=value_size, color="#222")) if values else {}),
        ))
        fig.update_layout({f"xaxis{sfx}": dict(axis_x, range=[x_lo, x_hi], dtick=1,
                                               domain=list(x_dom), anchor=f"y{sfx}"),
                           f"yaxis{sfx}": dict(axis_y, anchor=f"x{sfx}", tickmode="array",
                                               tickvals=list(part[name_col]))})
        ranks.append(f"ranks {i * k + 1}–{i * k + len(part)}")
    return ranks, x_doms


def plot_world_map_bars(
    df: pd.DataFrame,
    *,
    value_col: str = "value",
    code_col: str = "country_code",
    name_col: str = "country",
    low_label: str = "",
    high_label: str = "",
    vmid: float | None = None,
    vmin: float | None = None,
    vmax: float | None = None,
    title: str | None = None,
    ncols: int = 2,
    xlim: tuple[float, float] | None = None,
    row_height: float | None = None,
    label_chars: int | None = None,
    guides: bool = True,
    trim: bool = True,
    values: bool = False,
    value_fmt: str = ".2f",
    map_width: float = 0.7,
    palette: list[str] = DIVERGING_PALETTE,
    figsize: tuple[int, int | None] = (700, 1150),
    fn: str | Path | None = None,
    **_,
) -> go.Figure:
    """(a) world map with pole legend on top, (b) ranked bars split in ncols columns below.

    Same color rule as plot_world_map, shared by the map and the bars. Extra kwargs
    (e.g. low_desc) are ignored so a CULTURAL_VALUES spec can be passed with **spec.
    figsize is (width, height) in px; xlim / row_height / label_chars / guides as in plot_ranked_bars
    (with row_height the height follows the number of countries). map_width: map width as a
    fraction of the figure width (smaller → shorter figure). values: print each value next to its bar
    (value_fmt, e.g. ".2f"); columns get extra space for the numbers.
    """
    df = df.dropna(subset=[value_col])  # no bar for countries without data (grey on the map anyway)
    colorscale, vmin, vmax = _color_mapping(df[value_col], palette, vmin, vmax, vmid)
    W = figsize[0]
    k = math.ceil(len(df) / ncols)

    # vertical layout in px from the top
    map_top, map_bot = 0, 0.47 * W * map_width
    legend_y = map_bot + 18
    b_top = map_bot + 45
    bars_top = b_top + (20 if ncols > 1 else 8)
    H = bars_top + k * row_height + 24 if row_height else figsize[1]
    bars_bot = H - 24
    py = lambda px: 1 - px / H  # px from the top → paper y

    label_size = int(min(20, 0.8 * (bars_bot - bars_top) / k))
    tick_size = max(label_size, 12)
    x_doms = _bar_x_doms(ncols, _label_width(df[name_col], label_size, W, label_chars),
                         gap=0.04 if values else 0.02)

    fig = go.Figure(_choropleth(
        df, value_col, code_col, name_col, colorscale, vmin, vmax,
        colorbar=dict(
            orientation="h", x=0.5, y=py(legend_y), xanchor="center", yanchor="middle",
            len=0.3, thickness=14, outlinewidth=0, showticklabels=False,
        ),
    ))
    fig.update_geos(**GEO, domain=dict(x=[(1 - map_width) / 2, (1 + map_width) / 2],
                                      y=[py(map_bot), py(map_top)]))

    ranks, x_doms = _add_ranked_bars(fig, df, value_col, name_col, colorscale, vmin, vmax,
                                     y_dom=(py(bars_bot), py(bars_top)), x_doms=x_doms,
                                     label_size=label_size, tick_size=tick_size, width_px=W,
                                     xlim=xlim, guides=guides, trim=trim,
                                     values=values, value_fmt=value_fmt)

    note = dict(xref="paper", yref="paper", showarrow=False)
    fig.update_layout(
        title=dict(text=title, x=0.5, font=dict(size=14)) if title else None,
        width=W, height=H, margin=dict(l=10, r=10, t=30 if title else 0, b=0),
        paper_bgcolor="white", plot_bgcolor="white", font=FONT, bargap=0.25,
        shapes=[dict(type="rect", xref="paper", yref="paper", x0=0.86, x1=0.86 + 14 / W,
                     y0=py(legend_y + 7), y1=py(legend_y - 7),
                     fillcolor=MISSING_COLOR, line=dict(color="#999", width=0.5))],
        annotations=[
            # panel labels: inset from the left edge; "a" beside the top of the map (adds no height)
            dict(note, x=20 / W, y=py(map_top + 12), xanchor="left", yanchor="top",
                 text="<b>a</b>", font=dict(size=16)),
            dict(note, x=20 / W, y=py(b_top), xanchor="left", yanchor="top",
                 text="<b>b</b>", font=dict(size=16)),
            dict(note, x=0.34, y=py(legend_y), xanchor="right", yanchor="middle",
                 text=f"<b>{low_label}</b>", font=dict(size=14, color=LOW_COLOR)),
            dict(note, x=0.66, y=py(legend_y), xanchor="left", yanchor="middle",
                 text=f"<b>{high_label}</b>", font=dict(size=14, color=HIGH_COLOR)),
            dict(note, x=0.86 + 20 / W, y=py(legend_y), xanchor="left", yanchor="middle",
                 text="No data", font=dict(size=12)),
            *[dict(note, x=sum(x_dom) / 2, y=py(b_top), xanchor="center", yanchor="top",
                   text=r, font=dict(size=tick_size))
              for r, x_dom in zip(ranks, x_doms) if ncols > 1],
        ],
    )

    if fn is not None:
        _save(fig, fn)
    return fig


def plot_world_maps_grid(
    dfs: list[pd.DataFrame],
    specs: list[dict],
    *,
    value_col: str = "value",
    code_col: str = "country_code",
    name_col: str = "country",
    ncols: int = 2,
    panel_labels: str = "abcdefghij",
    palette: list[str] = DIVERGING_PALETTE,
    figsize: tuple[int, int] = (1200, 780),
    fn: str | Path | None = None,
) -> go.Figure:
    """Grid of world maps (one per df/spec), each with its pole legend and a bold panel label.

    Same color rule as plot_world_map, per map (spec vmin/vmax/vmid).
    specs: dicts with low_label, high_label, low_desc, high_desc (e.g. CULTURAL_VALUES entries).
    """
    W, H = figsize
    nrows = math.ceil(len(dfs) / ncols)
    cw, ch = W / ncols, H / nrows
    legend_h = 108  # px reserved under each map
    note = dict(xref="paper", yref="paper", showarrow=False)
    px_x = lambda px: px / W
    px_y = lambda px: 1 - px / H  # px from the top → paper y

    fig, annotations = go.Figure(), []
    for i, (df, spec) in enumerate(zip(dfs, specs)):
        r, c = divmod(i, ncols)
        x0, top, bot = c * cw, r * ch, (r + 1) * ch
        geo = "geo" if i == 0 else f"geo{i + 1}"
        colorscale, vmin, vmax = _color_mapping(df[value_col], palette, spec.get("vmin"),
                                                spec.get("vmax"), spec.get("vmid"))
        y_bar, y_desc = bot - legend_h + 28, bot - legend_h + 50
        fig.add_trace(_choropleth(
            df, value_col, code_col, name_col, colorscale, vmin, vmax,
            colorbar=dict(
                orientation="h", x=px_x(x0 + cw / 2), y=px_y(y_bar), xanchor="center", yanchor="middle",
                len=0.2 / ncols, thickness=18, outlinewidth=0, showticklabels=False,
            ),
        ).update(geo=geo))
        fig.update_layout({geo: dict(GEO, domain=dict(x=[px_x(x0 + 20), px_x(x0 + cw - 5)],
                                                       y=[px_y(bot - legend_h), px_y(top + 5)]))})
        xl, xr = px_x(x0 + cw * 0.37), px_x(x0 + cw * 0.63)
        annotations += [
            dict(note, x=px_x(x0 + 2), y=px_y(top + 2), xanchor="left", yanchor="top",
                 text=f"<b>{panel_labels[i]}</b>", font=dict(size=30)),
            dict(note, x=xl, y=px_y(y_bar), xanchor="right", yanchor="middle",
                 text=f"<b>{spec.get('low_label', '')}</b>", font=dict(size=22, color=LOW_COLOR)),
            dict(note, x=xr, y=px_y(y_bar), xanchor="left", yanchor="middle",
                 text=f"<b>{spec.get('high_label', '')}</b>", font=dict(size=22, color=HIGH_COLOR)),
            dict(note, x=xl, y=px_y(y_desc), xanchor="right", yanchor="top", align="right",
                 text=spec.get("low_desc", ""), font=dict(size=16)),
            dict(note, x=xr, y=px_y(y_desc), xanchor="left", yanchor="top", align="left",
                 text=spec.get("high_desc", ""), font=dict(size=16)),
        ]

    fig.update_layout(width=W, height=H, margin=dict(l=0, r=0, t=0, b=0),
                      paper_bgcolor="white", font=FONT, annotations=annotations)
    if fn is not None:
        _save(fig, fn)
    return fig


def plot_ranked_bars(
    df: pd.DataFrame,
    *,
    value_col: str = "value",
    name_col: str = "country",
    vmid: float | None = None,
    vmin: float | None = None,
    vmax: float | None = None,
    title: str | None = None,
    ncols: int = 2,
    xlim: tuple[float, float] | None = None,
    row_height: float | None = None,
    label_chars: int | None = None,
    guides: bool = True,
    trim: bool = False,
    values: bool = False,
    value_fmt: str = ".2f",
    palette: list[str] = DIVERGING_PALETTE,
    figsize: tuple[int, int] = (900, 1100),
    fn: str | Path | None = None,
    **_,
) -> go.Figure:
    """Countries ranked high→low as bars split over ncols columns (same color rule as
    plot_world_map). Fonts scale with the row height. Extra kwargs are ignored so a
    CULTURAL_VALUES spec can be passed with **spec.

    To make several plots look alike: xlim fixes the x range, row_height (px per bar) sets the height
    from the number of countries (figsize[1] is then ignored), and label_chars reserves the same
    label width (in characters) so bars start at the same x. guides: dotted line from name to bar.
    trim: each column spans only its own values (see _add_ranked_bars); overrides the shared xlim look.
    values: print each value next to its bar (value_fmt, e.g. ".2f").
    """
    df = df.dropna(subset=[value_col])  # no bar for countries without data
    colorscale, vmin, vmax = _color_mapping(df[value_col], palette, vmin, vmax, vmid)
    head, foot = (30 if ncols > 1 else 6), 26  # px for column titles / x tick labels
    rows = math.ceil(len(df) / ncols)
    W, H = figsize[0], (head + foot + rows * row_height) if row_height else figsize[1]
    label_size = int(min(20, 0.7 * (H - head - foot) / rows))
    tick_size = max(label_size, 16)

    x_doms = _bar_x_doms(ncols, _label_width(df[name_col], label_size, W, label_chars),
                         gap=0.04 if values else 0.02)

    fig = go.Figure()
    ranks, x_doms = _add_ranked_bars(fig, df, value_col, name_col, colorscale, vmin, vmax,
                             y_dom=(foot / H, 1 - head / H), x_doms=x_doms,
                             label_size=label_size, tick_size=tick_size, width_px=W, xlim=xlim, guides=guides,
                                     trim=trim, values=values, value_fmt=value_fmt)
    note = dict(xref="paper", yref="paper", showarrow=False)
    fig.update_layout(
        title=dict(text=title, x=0.5, font=dict(size=18)) if title else None,
        width=W, height=H, margin=dict(l=5, r=5, t=40 if title else 0, b=0),
        paper_bgcolor="white", plot_bgcolor="white", font=FONT, bargap=0.25,
        annotations=[dict(note, x=sum(x_dom) / 2, y=1, xanchor="center", yanchor="top",
                          text=r, font=dict(size=tick_size + 2))
                     for r, x_dom in zip(ranks, x_doms) if ncols > 1],
    )
    if fn is not None:
        _save(fig, fn)
    return fig


def plot_country_heatmap(
    table: pd.DataFrame,
    *,
    sort_by: str | None = None,
    vmid: float | None = 0.0,
    vmin: float | None = None,
    vmax: float | None = None,
    colorbar_title: str = "z-score",
    ncols: int = 2,
    palette: list[str] = DIVERGING_PALETTE,
    figsize: tuple[int, int] = (900, 1100),
    fn: str | Path | None = None,
) -> go.Figure:
    """Heatmap of a country × dimension table (index = country, columns = dimensions), rows split
    over ncols side-by-side blocks. One color mapping for all cells (same rule as the maps);
    missing values in grey. Rows sorted high→low by sort_by (default: first column); dimensions
    are not averaged because their poles mean different things.
    """
    t = table.sort_values(sort_by or table.columns[0], ascending=False)
    colorscale, vmin, vmax = _color_mapping(pd.Series(t.to_numpy().ravel()).dropna(), palette, vmin, vmax, vmid)

    W, H = figsize
    head, foot = 95, 62  # px for column labels / colorbar
    k = math.ceil(len(t) / ncols)
    label_size = int(min(20, 0.8 * (H - head - foot) / k))
    x_doms = _bar_x_doms(ncols, _label_width(t.index.to_series(), label_size, W))
    y_dom = [foot / H, 1 - head / H]

    fig = go.Figure()
    for j, x_dom in enumerate(x_doms):
        part = t.iloc[j * k:(j + 1) * k]
        sfx = "" if j == 0 else str(j + 1)
        cell = dict(x=list(part.columns), y=list(part.index), xgap=2, ygap=1,
                    xaxis=f"x{sfx}", yaxis=f"y{sfx}")
        # grey base layer = "no data", data layer on top (NaN cells stay transparent)
        fig.add_trace(go.Heatmap(z=[[1] * part.shape[1]] * len(part), **cell, hoverinfo="skip",
                                 colorscale=[[0, MISSING_COLOR], [1, MISSING_COLOR]], showscale=False))
        fig.add_trace(go.Heatmap(
            z=part.to_numpy(), **cell, colorscale=colorscale, zmin=vmin, zmax=vmax,
            hovertemplate="%{y} · %{x}: %{z:.2f}<extra></extra>", showscale=j == 0,
            colorbar=dict(orientation="h", x=0.45, y=0, xanchor="center", yanchor="bottom",
                          len=0.4, thickness=14, outlinewidth=0, tickfont=dict(size=14),
                          title=dict(text=colorbar_title, side="top", font=dict(size=14))),
        ))
        fig.update_layout({
            f"xaxis{sfx}": dict(domain=list(x_dom), anchor=f"y{sfx}", side="top", tickangle=-45,
                                tickfont=dict(size=max(label_size, 14)), showgrid=False),
            f"yaxis{sfx}": dict(domain=y_dom, anchor=f"x{sfx}", autorange="reversed",
                                tickfont=dict(size=label_size), ticks="", showgrid=False),
        })

    sq = 14 / H  # "No data" swatch next to the colorbar
    fig.update_layout(
        width=W, height=H, margin=dict(l=5, r=5, t=0, b=0),
        paper_bgcolor="white", plot_bgcolor="white", font=FONT,
        shapes=[dict(type="rect", xref="paper", yref="paper", x0=0.7, x1=0.7 + 14 / W, y0=7 / H, y1=7 / H + sq,
                     fillcolor=MISSING_COLOR, line=dict(color="#999", width=0.5))],
        annotations=[dict(xref="paper", yref="paper", showarrow=False, x=0.7 + 20 / W, y=7 / H + sq / 2,
                          xanchor="left", yanchor="middle", text="No data", font=dict(size=14))],
    )
    if fn is not None:
        _save(fig, fn)
    return fig
