r"""SI LaTeX table of the conjoint design (Table A1, si:tbl:attributes).

One row per randomized attribute: its levels and the network effect it tests.
Same look as the other SI tables (A7, A8--A11; `libs.effects.latex`): rows in
Figure 3 order with its IDs (R1, ..., A3), shaded and colored group-title rows.

The table holds no estimates; its text is `ATTRIBUTES` below, keyed by signal
(`libs.utils.constants.SIGNAL_GROUPS`), so the order and IDs are those of the
figures.
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.effects import latex
from libs.utils.constants import SIGNAL_GROUPS, SIGNAL_IDS


@dataclass(frozen=True)
class Attribute:
    """One conjoint attribute: its name, its levels and the effect it tests."""
    name: str
    levels: tuple[str, ...]
    effect: str
    note: str = ""        # mechanism behind the effect, printed in parentheses


ATTRIBUTES: dict[str, Attribute] = {
    "Broker advantages": Attribute(
        "Trusted referral", ("Has a trusted referral", "No referral"), "Broker advantage"),
    "Chaperone effects": Attribute(
        "Prestigious co-author", ("Has co-authored with a prestigious scholar", "Has not"),
        "Chaperone effect"),
    "Guilt by association": Attribute(
        "Unethical co-author", ("Has co-authored with an unethical scholar", "Has not"),
        "Guilt-by-association"),
    "Gender homophily": Attribute(
        "Gender", ("Male", "Female"), "In-group favoritism", "gender homophily"),
    "Location homophily": Attribute(
        "Country of residence", ("Local", "Lives abroad"), "In-group favoritism",
        "location homophily"),
    "Cumulative advantage": Attribute(
        "Number of citations", (r"$\approx$50", r"$\approx$500", r"$\approx$5000"),
        "Rich-get-richer", "cumulative advantage"),
    "Institutional prestige": Attribute(
        "University prestige", ("Prestigious university", "Non-prestigious university"),
        "Institutional prestige", "cumulative advantage"),
    "Seniority": Attribute(
        "Years of experience", ("3", "10", "20 years"), "Seniority effect",
        "cumulative advantage, first-mover advantage"),
}


@dataclass(frozen=True)
class AttributesTableSpec:
    """Wording and placement of Table A1."""
    label: str = "si:tbl:attributes"
    placement: str = "t"
    widths: tuple[float, float, float] = (0.22, 0.32, 0.36)   # column widths, \textwidth


SPEC = AttributesTableSpec()

CAPTION = "\n".join([
    r"\textbf{Conjoint attributes, levels, and corresponding network effects tested.}",
    r"Six attributes are binary and two (years of experience and citation count) have three levels, "
    r"yielding 576 unique candidate profiles.",
])


def _effect(signal: str, a: Attribute) -> str:
    note = f" ({a.note})" if a.note else ""
    return rf"{SIGNAL_IDS[signal]}\; {a.effect}{note}"


def _body() -> list[str]:
    out = []
    for gi, (group, signals) in enumerate(SIGNAL_GROUPS.items()):
        if gi:
            out.append(latex.GROUP_GAP)
        out += latex.group_title_rows(group, ncols=3)
        for si, signal in enumerate(signals):
            if si:
                out.append(latex.SIGNAL_GAP)
            a = ATTRIBUTES[signal]
            out.append(rf"{a.name} & {'; '.join(a.levels)} & {_effect(signal, a)}\\")
    return out


def make_table(spec: AttributesTableSpec = SPEC) -> str:
    """Table A1 as LaTeX (needs booktabs, array, and xcolor with the table option)."""
    cols = "".join(rf">{{\raggedright\arraybackslash}}p{{{w}\textwidth}}" for w in spec.widths)
    return "\n".join([
        rf"\begin{{table}}[{spec.placement}]",
        r"\centering",
        r"\caption{" + CAPTION + "\n}",
        rf"\label{{{spec.label}}}",
        *latex.define_group_colors(),
        *latex.COMPACT_SETUP,
        rf"\begin{{tabular}}{{@{{}}{cols}@{{}}}}",
        r"\toprule",
        r"Attribute & Levels & Network effect tested\\",
        r"\midrule",
        *_body(),
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table}",
        "",
    ])
