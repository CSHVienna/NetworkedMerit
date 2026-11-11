r"""SI LaTeX table of the base model (Table A7): average marginal effects (AME).

Same look as the compact predicted-probability tables (A8--A11,
`libs.effects.predprob_tables` with ``FIG3_STYLE``): Figure 3 order, IDs and
signs, shaded group rows, the SE in small type after its estimate. A model
summary block closes the table.

Inputs (`libs.utils.paths`): ``BASE_AMES_FILE`` (group, mechanism, contrast,
row_order, ame, se, p) and ``BASE_MODEL_SUMMARY_FILE`` (statistic, value), both
read as text so the numbers print as given. Both are provisional
(results/_provisional/: typed in from Table A7) until the model export arrives.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from libs.effects.contrasts import sort_contrasts
from libs.effects.predprob_tables import (FIG3_STYLE, SE_FONT, SIGNS, _color_name,
                                          _group_title_rows, _shown, _sign_tex)
from libs.utils.constants import GROUP_COLORS, GROUP_ID_PREFIX


@dataclass(frozen=True)
class AmeTableSpec:
    """Wording of Table A7. ``N`` and ``equation`` may be macros of the paper preamble."""
    label: str = "tab:si:tbl:base_ames"
    N: str = r"\NResponsesAnalyticalSample"
    equation: str = r"\tocheck{(\Cref{eq:baseline})}"


SPEC = AmeTableSpec()
# in the order of the table (relational, in-group, achievement signals)
REFERENCES = ("same referral status, same prestigious-collaboration status, same "
              "unethical-collaboration status, gender-neutral candidate profile, same-country "
              "residence, same citation count, same university-rank status, and same experience level")


def read_ames(path: str | Path) -> pd.DataFrame:
    """AMEs as text, with an integer ``row_order``."""
    tbl = pd.read_csv(path, dtype=str)
    tbl["row_order"] = tbl["row_order"].astype(int)
    return tbl


def read_summary(path: str | Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str)


def _num(x: str) -> str:
    """A number as math (proper minus sign, thousands separator kept)."""
    return "$" + str(x).replace(",", "{,}") + "$"


def caption(spec: AmeTableSpec = SPEC) -> str:
    return "\n".join([
        r"\textbf{Results of the model estimating the effects of candidate characteristics on hiring decisions.}",
        rf"Average marginal effects (AME) are based on a mixed-effects logistic regression model with "
        rf"respondent random intercepts {spec.equation}, with standard errors clustered by country in parentheses.",
        rf"Reference categories are {REFERENCES}.",
        rf"Estimates are based on $N = {spec.N}$ respondents.",
    ])


def _body(tbl: pd.DataFrame) -> list[str]:
    out = []
    for gi, (group, g) in enumerate(tbl.groupby("group", sort=False)):
        if gi:
            out.append(r"\addlinespace[4pt]")
        out += _group_title_rows(group, FIG3_STYLE, ncols=4)
        for mi, (mech, rows) in enumerate(g.groupby("mechanism", sort=False)):
            if mi:
                out.append(r"\addlinespace[2pt]")
            rows = rows.sort_values("row_order").reset_index(drop=True)
            label = f"{GROUP_ID_PREFIX.get(group, '')}{mi + 1}\\; {mech}"
            signs = SIGNS[len(rows)]
            for i, r in rows.iterrows():
                cells = [label if i == 0 else "",
                         _sign_tex(signs[i]) + _shown(r.contrast),
                         rf"{_num(r.ame)}\,{{{SE_FONT}({r.se})}}",
                         _num(r.p)]
                out.append(" & ".join(cells) + r"\\")
    return out


def _summary(summary: pd.DataFrame) -> list[str]:
    height, depth = FIG3_STYLE.shade_pad
    strut = rf"\rule[-{depth}ex]{{0pt}}{{{height + depth}ex}}"
    out = [r"\addlinespace[4pt]",
           rf"\rowcolor{{gray!{FIG3_STYLE.shade_pct}}}",
           rf"\multicolumn{{4}}{{@{{\hspace{{2pt}}}}l}}{{{strut}\textit{{\textbf{{Model summary}}}}}}\\",
           r"\addlinespace[1pt]"]
    out += [rf"\multicolumn{{3}}{{@{{}}l}}{{{r.statistic}}} & {_num(r.value)}\\"
            for r in summary.itertuples()]
    return out


def make_table(ames: pd.DataFrame, summary: pd.DataFrame, spec: AmeTableSpec = SPEC) -> str:
    """Table A7 as LaTeX (needs booktabs, and xcolor with the table option for the shading)."""
    tbl = sort_contrasts(ames)
    return "\n".join([
        r"\begin{table}[!h]",
        r"\centering",
        r"\caption{" + caption(spec) + "\n}",
        rf"\label{{{spec.label}}}",
        *[rf"\definecolor{{{_color_name(g)}}}{{HTML}}{{{h.lstrip('#')}}}" for g, h in GROUP_COLORS.items()],
        r"\footnotesize",
        r"\setlength{\tabcolsep}{4pt}",
        r"\renewcommand{\arraystretch}{0.95}",
        r"\begin{tabular}{@{}llrr@{}}",
        r"\toprule",
        rf"Mechanism & Contrast & AME\,{{{SE_FONT}(SE)}} & $p$\\",
        r"\midrule",
        *_body(tbl),
        *_summary(summary),
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table}",
        "",
    ])
