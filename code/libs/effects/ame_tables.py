r"""SI LaTeX table of the base model (Table A7): average marginal effects (AME).

Same look as the compact predicted-probability tables (A8--A11; shared pieces
in `libs.effects.latex`): Figure 3 order, IDs and signs, shaded group rows,
the SE in small type after its estimate. A model
summary block closes the table.

Inputs (`libs.utils.paths`): ``BASE_AMES_FILE`` (contrast, ame, se, p; its
group / mechanism columns are not used: each contrast names its signal, ID and
group, as in the figures) and ``BASE_MODEL_SUMMARY_FILE`` (statistic, value),
both read as text so the numbers print as given. Both are provisional
(results/_provisional/: typed in from Table A7) until the model export arrives.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from libs.effects import latex
from libs.effects.contrasts import signal_of, sort_contrasts
from libs.utils.constants import SIGNAL_GROUPS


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
    """AMEs as text, one row per contrast, with its ``signal`` and ``group``."""
    tbl = pd.read_csv(path, dtype=str)
    group_of = {s: g for g, signals in SIGNAL_GROUPS.items() for s in signals}
    tbl["signal"] = tbl["contrast"].map(signal_of)
    tbl["group"] = tbl["signal"].map(group_of)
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
    """Rows in Figure 3 order (``tbl`` sorted by `sort_contrasts`)."""
    out = []
    for gi, (group, g) in enumerate(tbl.groupby("group", sort=False)):
        if gi:
            out.append(latex.GROUP_GAP)
        out += latex.group_title_rows(group, ncols=4)
        for si, (signal, rows) in enumerate(g.groupby("signal", sort=False)):
            if si:
                out.append(latex.SIGNAL_GAP)
            for i, r in enumerate(rows.itertuples()):
                cells = [latex.signal_name(signal) if i == 0 else "",
                         latex.sign_tex(r.contrast) + latex.shown(r.contrast),
                         rf"{_num(r.ame)}\,{{{latex.SE_FONT}({r.se})}}",
                         _num(r.p)]
                out.append(" & ".join(cells) + r"\\")
    return out


def _summary(summary: pd.DataFrame) -> list[str]:
    out = [latex.GROUP_GAP,
           rf"\rowcolor{{gray!{latex.SHADE_PCT}}}",
           rf"\multicolumn{{4}}{{@{{\hspace{{2pt}}}}l}}{{{latex.strut()}\textit{{\textbf{{Model summary}}}}}}\\",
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
        *latex.define_group_colors(),
        *latex.COMPACT_SETUP,
        r"\begin{tabular}{@{}llrr@{}}",
        r"\toprule",
        rf"Mechanism & Contrast & AME\,{{{latex.SE_FONT}(SE)}} & $p$\\",
        r"\midrule",
        *_body(tbl),
        *_summary(summary),
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table}",
        "",
    ])
