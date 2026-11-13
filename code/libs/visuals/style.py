"""Look shared by the matplotlib figures: one style file, printed widths."""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb

from libs.utils.constants import GRID_COLOR

PAPER_STYLE = Path(__file__).with_name("paper.mplstyle")

# Printed figure widths in inches (Science: 1, 2 and 3 columns). Figures are
# drawn at these widths, so the font sizes of `paper.mplstyle` are the sizes
# on the page.
FIG_WIDTH: dict[str, float] = {"single": 2.24, "double": 4.76, "full": 7.24}


def set_paper_style() -> None:
    """Apply `paper.mplstyle` (fonts, sizes, line widths, PDF font embedding)."""
    plt.style.use(PAPER_STYLE)


def fontsize(name: str = "font.size", scale: float = 1.0) -> float:
    """A font size of the current style in points (e.g. "legend.fontsize"),
    times ``scale``; named sizes ("small", ...) are resolved against font.size."""
    from matplotlib.font_manager import FontProperties
    return FontProperties(size=plt.rcParams[name]).get_size_in_points() * scale


def tint(color, alpha: float) -> tuple[float, float, float]:
    """``color`` blended toward white: ``alpha`` = 1 keeps it, 0 gives white."""
    r, g, b = to_rgb(color)
    return (r + (1.0 - r) * (1.0 - alpha),
            g + (1.0 - g) * (1.0 - alpha),
            b + (1.0 - b) * (1.0 - alpha))


def style_axis(ax, grid: str | None = None, hide=("top", "right")) -> None:
    """Hide spines and draw a light grid behind the data along ``grid`` ("x"/"y")."""
    ax.spines[list(hide)].set_visible(False)
    if grid:
        getattr(ax, f"{grid}axis").grid(True, color=GRID_COLOR)   # width: grid.linewidth
        ax.set_axisbelow(True)


def percent_formatter(decimals: int = 0):
    """Tick formatter for shares in [0, 1] shown as percentages."""
    return plt.FuncFormatter(lambda v, _: f"{v:.{decimals}%}")


# The ASCII hyphen reads as a speck next to "+": text shows the typographic minus.
MINUS = "−"


def minus(text: str) -> str:
    """``text`` with every ASCII hyphen-minus replaced by the typographic minus
    (line IDs "R1-" -> "R1−", signed numbers "-3.4" -> "−3.4")."""
    return str(text).replace("-", MINUS)
