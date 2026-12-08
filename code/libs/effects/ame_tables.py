r"""SI LaTeX table of the base model (Table A7): average marginal effects (AME).

Same look as the compact predicted-probability tables (A8--A11; shared pieces
in `libs.effects.latex`): Figure 3 order, IDs and signs, shaded group rows,
the SE in small type after its estimate. A model
summary block closes the table.

Inputs (`libs.utils.paths`, results/pre/ame_mean_se/):

* ``BASE_AMES_FILE``: one row per contrast with unrounded ``AME, SE, p`` (also
  z and CI bounds, not shown). Its section / mechanism columns are not used:
  each contrast names its signal, ID and group, as in the figures.
* ``BASE_MODEL_SUMMARY_FILE`` (statistic, value): read as text so the values
  print as given; only the statistics in `SUMMARY_ROWS` are shown (N is in the
  caption).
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
DECIMALS = 3          # of the AMEs, SEs and p-values
P_FLOOR = .001        # p below this prints as "<.001"
# {statistic in the summary file: label printed}, in the order of the table
SUMMARY_ROWS = {
    "Countries (J)": "Countries ($J$)",
    "Respondent random-intercept variance": "Respondent random-intercept variance",
    "Respondent random-intercept SD": "Respondent random-intercept SD",
    "Respondent-level ICC": "Respondent-level ICC",
    "Marginal $R^2$": "Marginal $R^2$",
    "Conditional $R^2$": "Conditional $R^2$",
    "Log likelihood": "Log likelihood",
    "AIC": "AIC",
    "BIC": "BIC",
}


def _fmt_p(p: float) -> str:
    return f"<{P_FLOOR:.{DECIMALS}f}".replace("0.", ".", 1) if p < P_FLOOR else f"{p:.{DECIMALS}f}"


def read_ames(path: str | Path) -> pd.DataFrame:
    """AMEs as rounded text (``ame, se, p``), one row per contrast, with its ``signal`` and ``group``."""
    tbl = pd.read_csv(path)
    group_of = {s: g for g, signals in SIGNAL_GROUPS.items() for s in signals}
    tbl["ame"] = tbl["AME"].map(lambda x: f"{x:.{DECIMALS}f}")
    tbl["se"] = tbl["SE"].map(lambda x: f"{x:.{DECIMALS}f}")
    tbl["p"] = tbl["p"].map(_fmt_p)
    tbl["signal"] = tbl["contrast"].map(signal_of)
    tbl["group"] = tbl["signal"].map(group_of)
    return tbl


def read_summary(path: str | Path) -> pd.DataFrame:
    """The statistics of `SUMMARY_ROWS`, in its order and with its labels, as text."""
    summary = pd.read_csv(path, dtype=str).set_index("statistic")["value"]
    missing = set(SUMMARY_ROWS) - set(summary.index)
    if missing:
        raise KeyError(f"statistics not in {path}: {missing}")
    return pd.DataFrame({"statistic": list(SUMMARY_ROWS.values()),
                         "value": summary[list(SUMMARY_ROWS)].to_numpy()})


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
