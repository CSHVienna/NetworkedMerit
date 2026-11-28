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


class _CenteredArrowText:
    """Mixin for a text artist (`center_arrows`): laid out as its plain text,
    drawn with mathtext arrows on the plain text's baseline."""

    def _get_layout(self, renderer):
        from matplotlib.backends.backend_agg import RendererAgg
        from matplotlib.mathtext import MathTextParser
        drawn = self._text
        self._text = self._plain_text
        try:
            bbox, plain_lines, descent = super()._get_layout(renderer)
        finally:
            self._text = drawn
        _, lines, _ = super()._get_layout(renderer)
        dy = plain_lines[0][3] - lines[0][3]   # baseline of the plain first line
        if not isinstance(renderer, RendererAgg):
            # vector output (PDF, PS, SVG) draws mathtext above its baseline by
            # the rounding of its box height up to whole points: undo it
            glyphs = MathTextParser("path").parse(drawn, 72, self._fontproperties).glyphs
            dy -= renderer.points_to_pixels(glyphs[0][4])
        return bbox, [(line, wh, x, y + dy) for line, wh, x, y in lines], descent


def center_arrows(text) -> None:
    """Draw every "→" of the text artist ``text`` (a label, a `Text` or an
    annotation) centered on the lowercase letters.

    The text font's own arrow (Arial / Liberation Sans) sits low, so the arrow
    is drawn by mathtext (DejaVu Sans glyph). Everything else stays the plain
    text's: its box (so layout, `tight_layout` and the saved bounding box are
    unchanged) and its baseline, whatever the renderer. Hooks into matplotlib's
    private `Text._get_layout` (checked with matplotlib 3.10). A text without
    an arrow is left untouched."""
    plain = text.get_text()
    if "→" not in plain:
        return
    cls = type(text)
    if not issubclass(cls, _CenteredArrowText):
        text.__class__ = type(f"CenteredArrow{cls.__name__}", (_CenteredArrowText, cls), {})
    text._plain_text = plain
    text.set_text(plain.replace("→", r"$\mathrm{→}$"))


def plain_text(text) -> str:
    """The string of the text artist ``text`` as written (before `center_arrows`)."""
    return getattr(text, "_plain_text", text.get_text())
