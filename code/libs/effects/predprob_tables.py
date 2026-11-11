r"""SI LaTeX tables: predicted probability of selection at Low / Mean / High
values of each cultural index.

Low, Mean and High are the respondent mean minus / plus one SD (see
`libs.effects.loaders.respondent_index_stats`); their values are written in the
column headers. Three layouts:

* `make_table`          the original layout (estimate over SE, ``\multirow``);
* `make_table_compact`  estimate and SE on one line, smaller font;
* `make_table_compact` with a `CompactStyle` such as `FIG3_STYLE`: rows in
  Figure 3 order, with its IDs, signs and group colors, optionally greying the
  non-significant interactions.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from libs.effects.contrasts import sort_contrasts
from libs.utils.constants import (CONTRAST_DISPLAY_LABELS, CULTURAL_DIMENSIONS, FIG2_SIGNAL_ORDER,
                                  GROUP_COLORS, GROUP_ID_PREFIX, SIGNAL_CONTRASTS)

HEADER_DECIMALS = 2                       # decimals of the index values in headers
SE_FONT = r"\fontsize{6}{7}\selectfont"   # font of the SE in the compact tables
VAL_FONT = ""                             # font of the header index values
LOHI = (r"$\mathrm{Mean}-\mathit{SD}$", r"$\mathrm{Mean}+\mathit{SD}$")   # caption names of the outer columns
SIGNS = {2: ["+", "-"], 4: ["++", "+", "-", "--"]}   # Figure 3 signs per block size


def _shown(contrast: str) -> str:
    """Contrast as printed (e.g. "Fewer citations"); the data label stays the key."""
    return CONTRAST_DISPLAY_LABELS.get(contrast, contrast)


@dataclass(frozen=True)
class TableSpec:
    """Wording of one dimension's table. N / J are macros of the paper preamble."""
    name: str
    zscored: bool
    poles: tuple[str, str]
    label: str
    N: str
    J: str


TABLE_SPECS: dict[str, TableSpec] = {
    "universalism": TableSpec(
        "universalism", False, ("particularistic", "universalistic"),
        "tab:si:tbl:universalism_predicted_probabilities", r"\NResponsesUniv", r"\NCountriesUniv"),
    "collectivism": TableSpec(
        "collectivism", True, ("individualistic", "collectivistic"),
        "tab:si:tbl:collectivism_predicted_probabilities", r"\NResponsesCollect", r"\NCountriesCollect"),
    "power_distance": TableSpec(
        "power distance", True, ("low-power-distance", "high-power-distance"),
        "tab:si:tbl:powerdistance_predicted_probabilities", r"\NResponsesPower", r"\NCountriesPower"),
    "traditionalism": TableSpec(
        "traditionalism", True, ("secular", "traditional"),
        "tab:si:tbl:wvs_predicted_probabilities", r"\NResponsesTradi", r"\NCountriesTradi"),
}


@dataclass(frozen=True)
class CompactStyle:
    """Options of the compact layout."""
    figure3_order: bool = False           # rows as in the Figure 3 legend
    show_ids: bool = False                # mechanism prefixed with its ID (R1, G2, ...)
    show_signs: bool = False              # contrast prefixed with its sign (++, +, -, --)
    color_groups: bool = False            # group titles in their group color
    shade_group_rows: bool = False        # tinted group-title rows (needs xcolor[table])
    shade_pct: int = 15                   # tint strength (% color)
    shade_pad: tuple[float, float] = (2.6, 0.9)   # (height, depth) in ex of the shaded row
    grey_nonsignificant: bool = False     # grey rows whose interaction is not significant
    grey: str = "gray"
    significance_label: str = ""          # e.g. "Benjamini--Hochberg-adjusted "
    alpha: float = 0.05


COMPACT_STYLE = CompactStyle()
FIG3_STYLE = CompactStyle(figure3_order=True, show_ids=True, show_signs=True,
                          color_groups=True, shade_group_rows=True)


# ---------------------------------------------------------------------------
# Probability files (results/pre/predicted_probabilities_mean_sd/): one row per
# (contrast, Low / Mean / High), unrounded
# ---------------------------------------------------------------------------
# File stem of each dimension, when not its table_key.
FILE_KEYS = {"traditionalism": "wvs"}
VALUE_DECIMALS = 3                        # decimals of the probabilities and SEs
# Mechanism names as printed in these tables (data key -> label).
MECHANISM_LABELS = {"Broker advantages": "Broker advantage", "Chaperone effects": "Chaperone effect",
                    "Cumulative advantage": "Rich-get-richer"}
LEVEL_COLUMNS = {"Low": "low", "Mean": "mean", "High": "high"}
# Contrast order in the tables, when not that of SIGNAL_CONTRASTS.
ROW_CONTRAST_ORDER = {"Guilt by association": ["Not worked with unethical scholar",
                                               "Worked with unethical scholar"]}


def values_file(values_dir: str | Path, key: str) -> Path:
    """``<values_dir>/si_table_<stem>_predicted_probabilities.csv`` of a dimension."""
    stem = FILE_KEYS.get(key, CULTURAL_DIMENSIONS[key].table_key)
    return Path(values_dir) / f"si_table_{stem}_predicted_probabilities.csv"


def read_values(values_dir: str | Path, key: str) -> pd.DataFrame:
    """A dimension's probability file as one row per contrast: the estimates and
    SEs at Low / Mean / High (columns low, low_se, mean, ...) as text with
    `VALUE_DECIMALS`, and ``row_order`` (groups and signals as in Figure 2)."""
    long = pd.read_csv(values_file(values_dir, key))
    long["level"] = long["moderator_level"].map(LEVEL_COLUMNS)
    if long["level"].isna().any():
        raise KeyError(set(long.loc[long["level"].isna(), "moderator_level"]))
    fmt = lambda x: f"{x:.{VALUE_DECIMALS}f}"  # noqa: E731
    long["est"], long["se"] = long["estimate"].map(fmt), long["std.error"].map(fmt)
    wide = long.pivot(index=["mechanism", "contrast"], columns="level", values=["est", "se"])

    rows, order = [], 0
    for group, signals in FIG2_SIGNAL_ORDER.items():
        for signal in signals:
            for contrast in ROW_CONTRAST_ORDER.get(signal, SIGNAL_CONTRASTS[signal]):
                order += 1
                r = wide.loc[(signal, contrast)]
                rows.append(dict(dimension=CULTURAL_DIMENSIONS[key].table_key, group=group,
                                 mechanism=MECHANISM_LABELS.get(signal, signal),
                                 contrast=contrast, row_order=order,
                                 **{f"{lvl}{sfx}": r[(col, lvl)]
                                    for lvl in LEVEL_COLUMNS.values()
                                    for col, sfx in (("est", ""), ("se", "_se"))}))
    if order != len(wide):
        raise KeyError(f"{key}: unexpected contrasts in {values_file(values_dir, key)}")
    return pd.DataFrame(rows)


def moderator_stats(values_dir: str | Path, key: str, st: pd.Series) -> pd.Series:
    """``st`` (a row of `respondent_index_stats`) with mean, SD, Low and High
    replaced by the values the probabilities were evaluated at (the probability
    file's ``moderator_value`` / ``sample_sd``), and the outside-range flags updated."""
    long = pd.read_csv(values_file(values_dir, key))
    at = long.groupby("moderator_level")["moderator_value"].first()
    st = st.copy()
    st["low"], st["mean"], st["high"] = at["Low"], at["Mean"], at["High"]
    st["sd"] = long["sample_sd"].iloc[0]
    st["outside_low"] = st["low"] < st["country_min"]
    st["outside_high"] = st["high"] > st["country_max"]
    return st


def significance_lookup(pvalues_bh_file: str | Path, column: str = "p",
                        alpha: float = 0.05) -> Callable[[str, str], bool]:
    """``is_significant(key, contrast)`` from the BH p-value table.

    ``column`` is "p" (uncorrected, as in Figure 3) or "p_bh". Contrast labels
    are unique within a dimension, so rows are matched on them.
    """
    pvals = pd.read_csv(pvalues_bh_file)
    key_of = {d.label: k for k, d in CULTURAL_DIMENSIONS.items()}
    pvals["key"] = pvals["dimension"].map(key_of)
    if pvals["key"].isna().any():
        raise KeyError(set(pvals.loc[pvals["key"].isna(), "dimension"]))
    p_of = pvals.set_index(["key", "Contrast"])[column]

    def is_significant(key: str, contrast: str) -> bool:
        p = p_of.get((key, contrast))
        if p is None or pd.isna(p):
            raise KeyError(f"no p-value for {key} / {contrast}")
        return p < alpha
    return is_significant


# ---------------------------------------------------------------------------
# Pieces shared by all layouts
# ---------------------------------------------------------------------------
def _fmt(x, d=HEADER_DECIMALS):
    return f"${x:.{d}f}$"


def caption(key: str, st: pd.Series, lohi=("low", "high")) -> str:
    """Caption: what the entries are, where Low / Mean / High sit on the index."""
    spec = TABLE_SPECS[key]
    name, (lo_pole, hi_pole) = spec.name, spec.poles
    side = hi_pole if st["mean"] > 0 else lo_pole
    lines = [
        rf"\textbf{{Predicted probabilities of candidate selection by \textit{{{name}}}.}}",
        rf"Entries are predicted probabilities of selection from the respondent fixed-effects logit with a {name} interaction \tocheck{{(\Cref{{eq:interaction}})}}, with standard errors clustered by country in parentheses.",
        rf"Columns give the value of the {name} index at which the probabilities are evaluated: its mean across respondents (Mean), and one standard deviation across respondents ($\mathit{{SD}}$) below and above it.",
    ]
    rng = rf"observed range: {_fmt(st['country_min'])} to {_fmt(st['country_max'])}"
    if spec.zscored:
        lines.append(rf"The index is z-scored across countries, so 0 is the average country ({rng}).")
    else:
        lines.append(
            rf"The index is the mean of three indicators, each z-scored across countries, and is not re-standardized: "
            rf"across countries it has mean {_fmt(st['country_mean'])} and standard deviation {_fmt(st['country_sd'])}, "
            rf"so 0 is approximately the average country ({rng}).")
    # say so when Low and High do not reach the other side of the scale
    if np.sign(st["low"]) == np.sign(st["high"]):
        lines.append(
            rf"Because respondents are concentrated in {side} countries, {lohi[0]} and {lohi[1]} are relative to the sample: both lie on the {side} side of the average country.")
    if st["outside_low"] or st["outside_high"]:
        lines.append(r"$^\dagger$Outside the range of observed countries; the prediction is an extrapolation.")
    lines.append(rf"Estimates are based on $N = {spec.N}$ respondents from $J = {spec.J}$ countries.")
    return "\n".join(lines)


def _table(key, caption_text, setup, tabular, header, body, extra=()):
    """The table environment around a header and body."""
    return "\n".join([
        r"\begin{table}[!h]",
        r"\centering",
        r"\caption{" + caption_text + "\n}",
        rf"\label{{{TABLE_SPECS[key].label}}}",
        *extra,
        *setup,
        rf"\begin{{tabular}}{tabular}",
        header,
        *body,
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table}",
        "",
    ])


# ---------------------------------------------------------------------------
# Original layout
# ---------------------------------------------------------------------------
def _header(key, st):
    spec = TABLE_SPECS[key]
    # broken over lines so the spanning header is no wider than its columns
    scale = (r"(z-score; 0 = average country)" if spec.zscored
             else r"(mean of three z-scored indicators;\\0 $\approx$ average country)")
    dag_low = r"$^\dagger$" if st["outside_low"] else ""
    dag_high = r"$^\dagger$" if st["outside_high"] else ""
    cells = [
        rf"\makecell{{Low\\{{\footnotesize ($\mathrm{{Mean}}-\mathit{{SD}}$ = {_fmt(st['low'])}{dag_low})}}}}",
        rf"\makecell{{Mean\\{{\footnotesize (Mean = {_fmt(st['mean'])})}}}}",
        rf"\makecell{{High\\{{\footnotesize ($\mathrm{{Mean}}+\mathit{{SD}}$ = {_fmt(st['high'])}{dag_high})}}}}",
    ]
    return "\n".join([
        r"\toprule",
        rf" & & \multicolumn{{3}}{{c}}{{\makecell{{{spec.name.capitalize()} index\\{scale}}}}}\\",
        r"\cmidrule(lr){3-5}",
        "Mechanism & Contrast & " + " & ".join(cells) + r"\\",
        r"\midrule",
    ])


def _body(tbl):
    out = []
    for gi, (group, g) in enumerate(tbl.groupby("group", sort=False)):
        if gi:
            out.append(r"\midrule")
        out += [rf"\multicolumn{{5}}{{l}}{{\textit{{\textbf{{{group}}}}}}} \\", r"\midrule", ""]
        mechs = list(g.groupby("mechanism", sort=False))
        for mi, (mech, rows) in enumerate(mechs):
            rows = rows.sort_values("row_order").reset_index(drop=True)
            n = len(rows)
            for i, r in rows.iterrows():
                if i == n // 2:   # mechanism name spans its rows from the middle one
                    out.append(rf"\multirow[t]{{-2}}{{*}}{{\raggedright\arraybackslash {mech}}}")
                if n == 4 and i == 3:
                    out.append(r"\addlinespace")
                out.append(rf" & {_shown(r.contrast)} & \makecell{{{r.low}\\({r.low_se})}} & "
                           rf"\makecell{{{r['mean']}\\({r.mean_se})}} & \makecell{{{r.high}\\({r.high_se})}}\\")
            if mi < len(mechs) - 1:
                out.append(r"\cmidrule{1-5}")
                out.append("")
        out.append("")
    return "\n".join(out)


def make_table(key: str, st: pd.Series, tbl: pd.DataFrame) -> str:
    """Original layout: estimate over its SE, mechanism names with ``\\multirow``."""
    return _table(key, caption(key, st),
                  [r"\centering", r"\fontsize{8}{10}\selectfont"], "[t]{llccc}",
                  _header(key, st), ["", _body(tbl)])


# ---------------------------------------------------------------------------
# Compact layout
# ---------------------------------------------------------------------------
def _header_compact(key, st):
    dag_low = r"^\dagger" if st["outside_low"] else ""
    dag_high = r"^\dagger" if st["outside_high"] else ""
    vals = [
        rf"{{{VAL_FONT} ${st['low']:.{HEADER_DECIMALS}f}{dag_low}$}}",
        rf"{{{VAL_FONT} ${st['mean']:.{HEADER_DECIMALS}f}$}}",
        rf"{{{VAL_FONT} ${st['high']:.{HEADER_DECIMALS}f}{dag_high}$}}",
    ]
    return "\n".join([
        r"\toprule",
        rf" & & \multicolumn{{3}}{{c}}{{{TABLE_SPECS[key].name.capitalize()} index}}\\",
        r"\cmidrule(lr){3-5}",
        r"Mechanism & Contrast & $\mathrm{Mean}-\mathit{SD}$ & Mean & $\mathrm{Mean}+\mathit{SD}$\\",
        " & & " + " & ".join(vals) + r"\\",
        r"\midrule",
    ])


def _cell_compact(est, se):
    return rf"{est}\,{{{SE_FONT}({se})}}"


def _color_name(group):
    return "grp" + GROUP_ID_PREFIX.get(group, "X")


def _sign_tex(sign):
    sym = "".join({"+": "{+}", "-": "{-}"}[ch] for ch in sign)
    return rf"\makebox[1.9em][l]{{${sym}$}}"


def _group_title_rows(group, style, ncols=5):
    """Title row(s) of a signal group spanning ``ncols`` columns (optionally colored and shaded)."""
    title = rf"\textit{{\textbf{{{group}}}}}"
    colored = style.color_groups and group in GROUP_COLORS
    if colored:
        title = rf"\textcolor{{{_color_name(group)}}}{{{title}}}"
    if not style.shade_group_rows:
        return [rf"\multicolumn{{{ncols}}}{{@{{}}l}}{{{title}}}\\[1pt]"]
    shade = _color_name(group) if colored else "gray"
    height, depth = style.shade_pad
    strut = rf"\rule[-{depth}ex]{{0pt}}{{{height + depth}ex}}"
    return [rf"\rowcolor{{{shade}!{style.shade_pct}}}",
            rf"\multicolumn{{{ncols}}}{{@{{\hspace{{2pt}}}}l}}{{{strut}{title}}}\\",
            r"\addlinespace[1pt]"]


def _body_compact(tbl, style, is_significant):
    grey = lambda x: rf"\textcolor{{{style.grey}}}{{{x}}}"  # noqa: E731
    out = []
    for gi, (group, g) in enumerate(tbl.groupby("group", sort=False)):
        if gi:
            out.append(r"\addlinespace[4pt]")
        out += _group_title_rows(group, style)
        mechs = list(g.groupby("mechanism", sort=False))
        for mi, (mech, rows) in enumerate(mechs):
            if mi:
                out.append(r"\addlinespace[2pt]")
            rows = rows.sort_values("row_order").reset_index(drop=True)
            # the mechanism name is grey too when none of its contrasts is significant
            any_sig = not style.grey_nonsignificant or any(map(is_significant, rows["contrast"]))
            mech_label = (f"{GROUP_ID_PREFIX.get(group, '')}{mi + 1}\\; {mech}"
                          if style.show_ids else mech)
            signs = SIGNS.get(len(rows)) if style.show_signs else None
            for i, r in rows.iterrows():
                m = (mech_label if any_sig else grey(mech_label)) if i == 0 else ""
                contrast = _sign_tex(signs[i]) + _shown(r.contrast) if signs else _shown(r.contrast)
                cells = [contrast, _cell_compact(r.low, r.low_se),
                         _cell_compact(r["mean"], r.mean_se), _cell_compact(r.high, r.high_se)]
                if style.grey_nonsignificant and not is_significant(r.contrast):
                    cells = [grey(c) for c in cells]
                out.append(rf"{m} & " + " & ".join(cells) + r"\\")
    return "\n".join(out)


def _caption_compact(key, st, style):
    text = caption(key, st, LOHI)
    if not style.grey_nonsignificant:
        return text
    name = TABLE_SPECS[key].name
    return text + "\n" + (
        rf"Rows in grey: the interaction between the attribute level and the {name} index is not significant "
        rf"({style.significance_label}$p \geq {str(style.alpha).lstrip('0')}$), i.e.\ the effect of that level, relative to the "
        rf"attribute's reference level, does not vary significantly with the {name} index.")


def make_table_compact(key: str, st: pd.Series, tbl: pd.DataFrame,
                       style: CompactStyle = COMPACT_STYLE,
                       is_significant: Callable[[str], bool] | None = None) -> str:
    """Compact layout: estimate and SE on one line, a small gap between mechanisms.

    ``is_significant(contrast)`` is needed with ``style.grey_nonsignificant``.
    """
    if style.figure3_order:
        tbl = sort_contrasts(tbl)
    colors = ([rf"\definecolor{{{_color_name(g)}}}{{HTML}}{{{h.lstrip('#')}}}"
               for g, h in GROUP_COLORS.items()]
              if style.color_groups or style.shade_group_rows else [])
    return _table(key, _caption_compact(key, st, style),
                  [r"\footnotesize", r"\setlength{\tabcolsep}{4pt}",
                   r"\renewcommand{\arraystretch}{0.95}"],
                  "{@{}llccc@{}}", _header_compact(key, st),
                  [_body_compact(tbl, style, is_significant or (lambda c: True))],
                  extra=colors)
