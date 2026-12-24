#!/usr/bin/env python3
"""Figure 3: predicted probability of selection across cultural dimensions.

Lines and confidence bands come from --values-file (estimate, conf.low,
conf.high); a contrast is drawn opaque when its p-value in --pvalues-file is
below --alpha and faded to --nonsignificant-alpha otherwise. The p-value is
uncorrected, or with --bh Benjamini-Hochberg-adjusted over all 80 tests (the
file's q_value). Writes
<out-dir>/pred_supergroups_RQ2-5[_v<version>][_sd<style>][_bh].<ext>; PNGs
get a title, PDFs do not.

The defaults draw all contrasts, both poles on the x-axes, random-choice
line, culture strip and non-significant lines at opacity 0.1. The respondent
mean -/+ 1 SD is marked only when --sd-range-style is given; the paper figure
draws it as a box on the strip (--sd-range-style box, file name ..._sdbox).

Examples (from the repository root):
  python code/scripts_py/plot_AME_culture.py --version 20 --sd-range-style box       # paper figure (_sdbox)
  python code/scripts_py/plot_AME_culture.py --version 20 --sd-range-style box --bh  # BH significance (_sdbox_bh)
  python code/scripts_py/plot_AME_culture.py --version 20                            # without the range
  python code/scripts_py/plot_AME_culture.py --version 20 --sd-range-style strip     # another range style
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.effects.loaders import load_fig3, respondent_sd_range  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import add_alpha_arg, add_figure_args, make_parser  # noqa: E402
from libs.utils.ios import output_stem, save_figure  # noqa: E402
from libs.visuals.predprob_culture import TITLE, X_REFERENCE_STYLES, plot_figure3  # noqa: E402
from libs.visuals.style import fontsize, set_paper_style  # noqa: E402

SD_RANGE_SUFFIX = {"shade": "_sdrange", "brackets": "_sdbrackets", "strip": "_sdstrip", "box": "_sdbox"}


def parse_args():
    ap = make_parser(__doc__)
    ap.add_argument("--values-file", type=Path, default=paths.FIG3_VALUES_FILE,
                    help="predicted values per panel, x and contrast (default: %(default)s)")
    ap.add_argument("--pvalues-file", type=Path, default=paths.FIG3_PVALUES_FILE,
                    help="p-value per panel and contrast (default: %(default)s)")
    ap.add_argument("--values-dir", type=Path, default=paths.PREDPROB_VALUES_DIR,
                    help="SI-table probabilities at the respondent mean -/+ 1 SD, whose index "
                         "values --sd-range-style marks (default: %(default)s)")
    add_figure_args(ap, paths.PREDPROB_PLOTS_DIR)
    ap.add_argument("--font-scale", type=float, default=1.0,
                    help="multiply the font sizes of the paper style by this factor (default: 1)")
    ap.add_argument("--bipolar", action=argparse.BooleanOptionalAction, default=True,
                    help="label each x-axis with both poles of the dimension (default: on)")
    ap.add_argument("--level-labels", action="store_true",
                    help="name the plotted level in the legend, e.g. 'Guilt-by-association "
                         "(unethical co-author)'; only with --values-to-show positive")
    ap.add_argument("--values-to-show", choices=("all", "positive", "negative"), default="all",
                    help="contrasts drawn: all (default), only where the signal is present "
                         "(positive) or only their counterparts (negative)")
    add_alpha_arg(ap)
    ap.add_argument("--bh", action="store_true",
                    help="significance after Benjamini-Hochberg instead of uncorrected p; "
                         "adds _bh to the file name")
    ap.add_argument("--nonsignificant-alpha", type=float, default=0.1,
                    help="opacity of a non-significant line, band and ID (0 hides them; default: %(default)s)")
    ap.add_argument("--show-random", action=argparse.BooleanOptionalAction, default=True,
                    help="dashed reference line at y = 0.5 (random choice; default: on)")
    ap.add_argument("--show-culture-colors", action=argparse.BooleanOptionalAction, default=True,
                    help="color gradient of the dimension under each x-axis, as in the maps (default: on)")
    ap.add_argument("--sd-range-style", choices=X_REFERENCE_STYLES, default=None,
                    help="mark the respondent mean and +-1 SD of each index (the Low / Mean / "
                         "High of the SI tables, --values-dir), drawn as: shade (band and lines), "
                         "brackets, strip or box (the paper figure; both on the culture strip, "
                         "need --show-culture-colors); adds _sdrange / _sdbrackets / _sdstrip / "
                         "_sdbox to the file name. Default: not marked")
    ap.add_argument("--culture-strip-height", type=float, default=None,
                    help="strip height in points, as printed (default: 3.6 with strip/box, else 2.2)")
    return ap.parse_args()


def main():
    args = parse_args()
    set_paper_style()
    df = load_fig3(args.values_file, args.pvalues_file, alpha=args.alpha, use_bh=args.bh)

    # respondent mean +- 1 SD per dimension
    x_reference = None
    if args.sd_range_style:
        x_reference = respondent_sd_range(args.values_dir)
        for name, ref in x_reference.items():
            print(f"{name}: -1 SD = {ref['low']:.2f}, M = {ref['mean']:.2f}, +1 SD = {ref['high']:.2f}")

    fig = plot_figure3(df, values_to_show=args.values_to_show, level_labels=args.level_labels,
                       bipolar=args.bipolar, nonsignificant_alpha=args.nonsignificant_alpha,
                       show_random=args.show_random, show_culture_colors=args.show_culture_colors,
                       x_reference=x_reference, sd_range_style=args.sd_range_style,
                       culture_strip_height=args.culture_strip_height, font_scale=args.font_scale)

    # PNGs get a title (above the top legend); PDFs (paper) do not
    title = fig.suptitle(TITLE, y=1.0, va="bottom", fontsize=fontsize("figure.titlesize", args.font_scale))
    # one file per range style and significance test, so they can coexist
    stem = output_stem(args.out_dir, "pred_supergroups_RQ2-5", args.version)
    suffix = (SD_RANGE_SUFFIX[args.sd_range_style] if args.sd_range_style else "") + ("_bh" if args.bh else "")
    stem = stem.with_name(stem.name + suffix)
    for ext in args.ext:
        title.set_visible(ext == "png")
        for path in save_figure(fig, stem, [ext], close=False):
            print("saved", path)


if __name__ == "__main__":
    main()
