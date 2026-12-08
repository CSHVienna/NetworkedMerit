r"""Pieces shared by the SI LaTeX tables (A1, A7, A8--A11).

Every table names signals, contrasts and groups the same way as the figures:
signal names from `SIGNAL_LABELS` with their Figure 3 ID (R1, ..., A3),
contrast signs (++, +, -, --) from `libs.effects.contrasts`, and group titles
colored and shaded with `GROUP_COLORS`.
"""

from libs.effects.contrasts import contrast_suffix
from libs.utils.constants import (CONTRAST_DISPLAY_LABELS, GROUP_COLORS, GROUP_ID_PREFIX,
                                  SIGNAL_IDS, SIGNAL_LABELS)

SE_FONT = r"\fontsize{6}{7}\selectfont"   # font of the SE after its estimate
SHADE_PCT = 15                            # tint of the shaded group-title rows (% color)
SHADE_PAD = (2.6, 0.9)                    # (height, depth) in ex of a shaded row
GROUP_GAP, SIGNAL_GAP = r"\addlinespace[4pt]", r"\addlinespace[2pt]"
# Font and spacing of the compact tables.
COMPACT_SETUP = (r"\footnotesize", r"\setlength{\tabcolsep}{4pt}",
                 r"\renewcommand{\arraystretch}{0.95}")


def shown(contrast: str) -> str:
    """Contrast as printed (e.g. "Fewer citations"); the data label stays the key."""
    return CONTRAST_DISPLAY_LABELS.get(contrast, contrast)


def signal_name(signal: str, with_id: bool = True) -> str:
    """Signal as printed, e.g. ``R1\\; Broker advantage`` (or without its ID)."""
    name = SIGNAL_LABELS.get(signal, signal)
    return rf"{SIGNAL_IDS[signal]}\; {name}" if with_id else name


def sign_tex(contrast: str) -> str:
    """Sign of a contrast (``++``, ``+``, ``-``, ``--``) in a fixed-width box."""
    sym = "".join({"+": "{+}", "-": "{-}"}[ch] for ch in contrast_suffix(contrast))
    return rf"\makebox[1.9em][l]{{${sym}$}}"


def color_name(group: str) -> str:
    """LaTeX color name of a signal group (grpR, grpG, grpA)."""
    return "grp" + GROUP_ID_PREFIX.get(group, "X")


def define_group_colors() -> list[str]:
    r"""``\definecolor`` lines of the group colors (needs xcolor)."""
    return [rf"\definecolor{{{color_name(g)}}}{{HTML}}{{{h.lstrip('#')}}}"
            for g, h in GROUP_COLORS.items()]


def strut(pad: tuple[float, float] = SHADE_PAD) -> str:
    """Invisible rule giving a shaded row its height and depth."""
    height, depth = pad
    return rf"\rule[-{depth}ex]{{0pt}}{{{height + depth}ex}}"


def group_title_rows(group: str, ncols: int, colored: bool = True,
                     shaded: bool = True) -> list[str]:
    """Title row(s) of a signal group spanning ``ncols`` columns: bold italic,
    in the group color (``colored``) on a tinted row (``shaded``, needs xcolor[table])."""
    title = rf"\textit{{\textbf{{{group}}}}}"
    colored = colored and group in GROUP_COLORS
    if colored:
        title = rf"\textcolor{{{color_name(group)}}}{{{title}}}"
    if not shaded:
        return [rf"\multicolumn{{{ncols}}}{{@{{}}l}}{{{title}}}\\[1pt]"]
    shade = color_name(group) if colored else "gray"
    return [rf"\rowcolor{{{shade}!{SHADE_PCT}}}",
            rf"\multicolumn{{{ncols}}}{{@{{\hspace{{2pt}}}}l}}{{{strut()}{title}}}\\",
            r"\addlinespace[1pt]"]
