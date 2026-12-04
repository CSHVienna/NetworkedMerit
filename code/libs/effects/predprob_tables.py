r"""SI LaTeX tables: predicted probability of selection at Low / Mean / High
values of each cultural index.

Low, Mean and High are the respondent mean minus / plus one SD, the values the
probabilities were evaluated at (`libs.effects.loaders.respondent_index_stats`);
they are written in the column headers. Three layouts:

* `make_table`          the original layout (estimate over SE, ``\multirow``);
* `make_table_compact`  estimate and SE on one line, smaller font;
* `make_table_compact` with a `CompactStyle` such as `FIG3_STYLE`: rows in
  Figure 3 order, with its IDs, signs and group colors, optionally greying the
  non-significant interactions.

Signals, contrasts and groups are named as in the figures (`libs.effects.latex`);
dimensions by `libs.utils.constants.CULTURAL_DIMENSIONS`.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from libs.effects import latex
from libs.effects.contrasts import sort_contrasts
from libs.effects.loaders import LEVELS, values_file
from libs.effects.multiple_testing import bh_table
from libs.utils.constants import ALPHA, CULTURAL_DIMENSIONS, SIGNAL_CONTRASTS, SIGNAL_GROUPS

HEADER_DECIMALS = 2                       # decimals of the index values in headers
VALUE_DECIMALS = 3                        # decimals of the probabilities and SEs
VAL_FONT = ""                             # font of the header index values
LOHI = (r"$\mathrm{Mean}-\mathit{SD}$", r"$\mathrm{Mean}+\mathit{SD}$")   # caption names of the outer columns


@dataclass(frozen=True)
class TableSpec:
    """Label of one dimension's table. N / J are macros of the paper preamble."""
    label: str
    N: str
    J: str


TABLE_SPECS: dict[str, TableSpec] = {
    "universalism": TableSpec("tab:si:tbl:universalism_predicted_probabilities",
                              r"\NResponsesUniv", r"\NCountriesUniv"),
    "collectivism": TableSpec("tab:si:tbl:collectivism_predicted_probabilities",
                              r"\NResponsesCollect", r"\NCountriesCollect"),
    "power_distance": TableSpec("tab:si:tbl:powerdistance_predicted_probabilities",
                                r"\NResponsesPower", r"\NCountriesPower"),
    "traditionalism": TableSpec("tab:si:tbl:wvs_predicted_probabilities",
                                r"\NResponsesTradi", r"\NCountriesTradi"),
}


def _name(key: str) -> str:
    """Dimension name inside a sentence ("power distance")."""
    return CULTURAL_DIMENSIONS[key].label.lower()


@dataclass(frozen=True)
class CompactStyle:
    """Options of the compact layout."""
    figure3_order: bool = False           # rows as in the Figure 3 legend
    show_ids: bool = False                # signal prefixed with its ID (R1, G2, ...)
    show_signs: bool = False              # contrast prefixed with its sign (++, +, -, --)
    color_groups: bool = False            # group titles in their group color
    shade_group_rows: bool = False        # tinted group-title rows (needs xcolor[table])
    grey_nonsignificant: bool = False     # grey rows whose interaction is not significant
    grey: str = "gray"
    significance_label: str = ""          # e.g. "Benjamini--Hochberg-adjusted "
    alpha: float = ALPHA


COMPACT_STYLE = CompactStyle()
FIG3_STYLE = CompactStyle(figure3_order=True, show_ids=True, show_signs=True,
                          color_groups=True, shade_group_rows=True)


# ---------------------------------------------------------------------------
# Probability files (results/pre/predicted_probabilities_mean_sd/): one row per
# (contrast, Low / Mean / High), unrounded
# ---------------------------------------------------------------------------
# Row order of the original layout (the order of the earlier Figure 2; the
# compact Figure 3 version re-sorts them by `CONTRAST_ORDER`): groups and
# signals, and the contrasts when not in the order of SIGNAL_CONTRASTS.
ROW_SIGNAL_ORDER = {**SIGNAL_GROUPS,
                    "Achievement signals": ["Institutional prestige", "Seniority", "Cumulative advantage"]}
ROW_CONTRAST_ORDER = {"Guilt by association": ["Not worked with unethical scholar",
                                               "Worked with unethical scholar"]}


def read_values(values_dir: str | Path, key: str) -> pd.DataFrame:
    """A dimension's probability file as one row per contrast: group, signal
    (data key), contrast, the estimates and SEs at Low / Mean / High (columns
    low, low_se, mean, ...) as text with `VALUE_DECIMALS`, and ``row_order``
    (`ROW_SIGNAL_ORDER`, `ROW_CONTRAST_ORDER`)."""
    long = pd.read_csv(values_file(values_dir, key))
    long["level"] = long["moderator_level"].map(LEVELS)
    if long["level"].isna().any():
        raise KeyError(set(long.loc[long["level"].isna(), "moderator_level"]))
    fmt = lambda x: f"{x:.{VALUE_DECIMALS}f}"  # noqa: E731
    long["est"], long["se"] = long["estimate"].map(fmt), long["std.error"].map(fmt)
    wide = long.pivot(index=["mechanism", "contrast"], columns="level", values=["est", "se"])

    rows, order = [], 0
    for group, signals in ROW_SIGNAL_ORDER.items():
        for signal in signals:
            for contrast in ROW_CONTRAST_ORDER.get(signal, SIGNAL_CONTRASTS[signal]):
                order += 1
                r = wide.loc[(signal, contrast)]
                rows.append(dict(dimension=CULTURAL_DIMENSIONS[key].table_key, group=group,
                                 signal=signal, contrast=contrast, row_order=order,
                                 **{f"{lvl}{sfx}": r[(col, lvl)]
                                    for lvl in LEVELS.values()
                                    for col, sfx in (("est", ""), ("se", "_se"))}))
    if order != len(wide):
        raise KeyError(f"{key}: unexpected contrasts in {values_file(values_dir, key)}")
    return pd.DataFrame(rows)


def significance_lookup(pvalues_file: str | Path, alpha: float = ALPHA,
                        use_bh: bool = False) -> Callable[[str, str], bool]:
    """``is_significant(key, contrast)``: whether the Figure 3 interaction test of
    a contrast (``pvalues_file``, read by `bh_table`) has uncorrected p < ``alpha``,
    or with ``use_bh`` BH-adjusted p < ``alpha``.

    Contrast labels are unique within a dimension, so tests are matched on
    dimension key + contrast label.
    """
    tests = bh_table(pvalues_file, alpha)
    key_of = {d.panel: k for k, d in CULTURAL_DIMENSIONS.items()}
    unknown = set(tests["panel"]) - set(key_of)
    if unknown:
        raise KeyError(f"unknown panels {sorted(unknown)} in {pvalues_file}")
    sig_of = dict(zip(zip(tests["panel"].map(key_of), tests["Contrast"]),
                      tests["sig_bh" if use_bh else "sig_raw"]))

    def is_significant(key: str, contrast: str) -> bool:
        if (key, contrast) not in sig_of:
            raise KeyError(f"no p-value for {key} / {contrast}")
        return sig_of[(key, contrast)]
    return is_significant


# ---------------------------------------------------------------------------
# Pieces shared by all layouts
# ---------------------------------------------------------------------------
def _fmt(x, d=HEADER_DECIMALS):
    return f"${x:.{d}f}$"


def caption(key: str, st: pd.Series, lohi=("low", "high")) -> str:
    """Caption: what the entries are, where Low / Mean / High sit on the index."""
    dim, name = CULTURAL_DIMENSIONS[key], _name(key)
    lo_pole, hi_pole = dim.poles
    side = hi_pole if st["mean"] > 0 else lo_pole
    lines = [
        rf"\textbf{{Predicted probabilities of candidate selection by \textit{{{name}}}.}}",
        rf"Entries are predicted probabilities of selection from the respondent fixed-effects logit with a {name} interaction \tocheck{{(\Cref{{eq:interaction}})}}, with standard errors clustered by country in parentheses.",
        rf"Columns give the value of the {name} index at which the probabilities are evaluated: its mean across respondents (Mean), and one standard deviation across respondents ($\mathit{{SD}}$) below and above it.",
    ]
    rng = rf"observed range: {_fmt(st['country_min'])} to {_fmt(st['country_max'])}"
    if dim.zscored:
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
    spec = TABLE_SPECS[key]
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
    dim = CULTURAL_DIMENSIONS[key]
    # broken over lines so the spanning header is no wider than its columns
    scale = (r"(z-score; 0 = average country)" if dim.zscored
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
        rf" & & \multicolumn{{3}}{{c}}{{\makecell{{{dim.label} index\\{scale}}}}}\\",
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
        signals = list(g.groupby("signal", sort=False))
        for si, (signal, rows) in enumerate(signals):
            rows = rows.sort_values("row_order").reset_index(drop=True)
            n = len(rows)
            for i, r in rows.iterrows():
                if i == n // 2:   # signal name spans its rows from the middle one
                    out.append(rf"\multirow[t]{{-2}}{{*}}{{\raggedright\arraybackslash "
                               rf"{latex.signal_name(signal, with_id=False)}}}")
                if n == 4 and i == 3:
                    out.append(r"\addlinespace")
                out.append(rf" & {latex.shown(r.contrast)} & \makecell{{{r.low}\\({r.low_se})}} & "
                           rf"\makecell{{{r['mean']}\\({r.mean_se})}} & \makecell{{{r.high}\\({r.high_se})}}\\")
            if si < len(signals) - 1:
                out.append(r"\cmidrule{1-5}")
                out.append("")
        out.append("")
    return "\n".join(out)


def make_table(key: str, st: pd.Series, tbl: pd.DataFrame) -> str:
    """Original layout: estimate over its SE, signal names with ``\\multirow``."""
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
        rf" & & \multicolumn{{3}}{{c}}{{{CULTURAL_DIMENSIONS[key].label} index}}\\",
        r"\cmidrule(lr){3-5}",
        r"Mechanism & Contrast & $\mathrm{Mean}-\mathit{SD}$ & Mean & $\mathrm{Mean}+\mathit{SD}$\\",
        " & & " + " & ".join(vals) + r"\\",
        r"\midrule",
    ])


def _cell_compact(est, se):
    return rf"{est}\,{{{latex.SE_FONT}({se})}}"


def _body_compact(tbl, style, is_significant):
    grey = lambda x: rf"\textcolor{{{style.grey}}}{{{x}}}"  # noqa: E731
    out = []
    for gi, (group, g) in enumerate(tbl.groupby("group", sort=False)):
        if gi:
            out.append(latex.GROUP_GAP)
        out += latex.group_title_rows(group, 5, style.color_groups, style.shade_group_rows)
        for si, (signal, rows) in enumerate(g.groupby("signal", sort=False)):
            if si:
                out.append(latex.SIGNAL_GAP)
            rows = rows.sort_values("row_order").reset_index(drop=True)
            # the signal name is grey too when none of its contrasts is significant
            any_sig = not style.grey_nonsignificant or any(map(is_significant, rows["contrast"]))
            name = latex.signal_name(signal, with_id=style.show_ids)
            for i, r in rows.iterrows():
                m = (name if any_sig else grey(name)) if i == 0 else ""
                contrast = (latex.sign_tex(r.contrast) if style.show_signs else "") + latex.shown(r.contrast)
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
    name = _name(key)
    return text + "\n" + (
        rf"Rows in grey: the interaction between the attribute level and the {name} index is not significant "
        rf"({style.significance_label}$p \geq {str(style.alpha).lstrip('0')}$), i.e.\ the effect of that level, relative to the "
        rf"attribute's reference level, does not vary significantly with the {name} index.")


def make_table_compact(key: str, st: pd.Series, tbl: pd.DataFrame,
                       style: CompactStyle = COMPACT_STYLE,
                       is_significant: Callable[[str], bool] | None = None) -> str:
    """Compact layout: estimate and SE on one line, a small gap between signals.

    ``is_significant(contrast)`` is needed with ``style.grey_nonsignificant``.
    """
    if style.figure3_order:
        tbl = sort_contrasts(tbl)
    colors = latex.define_group_colors() if style.color_groups or style.shade_group_rows else []
    return _table(key, _caption_compact(key, st, style), list(latex.COMPACT_SETUP),
                  "{@{}llccc@{}}", _header_compact(key, st),
                  [_body_compact(tbl, style, is_significant or (lambda c: True))],
                  extra=colors)
