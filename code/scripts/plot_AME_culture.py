#!/usr/bin/env python3
"""Figure 3: predicted probability of selection across cultural dimensions.

Lines and confidence bands come from --values-file (estimate, conf.low,
conf.high); a contrast is drawn opaque when its p-value in --pvalues-file is
below --alpha and faded to --nonsignificant-alpha otherwise. Writes
<out-dir>/pred_supergroups_RQ2-5[_v<version>][_sd<style>].<ext>; PNGs get a
title, PDFs do not.

Example (paper figure, from the repository root):
  python code/scripts/plot_AME_culture.py --version 20 --bipolar \\
      --values-to-show all --nonsignificant-alpha 0.1 --show-random --show-culture-colors
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.effects.loaders import load_fig3, respondent_sd_range  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import add_figure_args, make_parser  # noqa: E402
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
    ap.add_argument("--country-file", type=Path, default=paths.FIG3_COUNTRY_FILE,
                    help="country index values with n_respondents, for --show-sd-range "
                         "(default: %(default)s)")
    add_figure_args(ap, paths.PREDPROB_PLOTS_DIR)
    ap.add_argument("--font-scale", type=float, default=1.0,
                    help="multiply the font sizes of the paper style by this factor (default: 1)")
    ap.add_argument("--bipolar", action="store_true",
                    help="label each x-axis with both poles of the dimension")
    ap.add_argument("--level-labels", action="store_true",
                    help="name the plotted level in the legend, e.g. 'Guilt-by-association "
                         "(unethical co-author)'; only with --values-to-show positive")
    ap.add_argument("--values-to-show", choices=("all", "positive", "negative"), default="positive",
                    help="contrasts drawn: where the signal is present (positive, default), "
                         "their counterparts (negative) or both (all)")
    ap.add_argument("--alpha", type=float, default=0.05,
                    help="significance threshold for the p-values")
    ap.add_argument("--nonsignificant-alpha", type=float, default=0.2,
                    help="opacity of a non-significant line, band and ID (0 hides them)")
    ap.add_argument("--show-random", action="store_true",
                    help="dashed reference line at y = 0.5 (random choice)")
    ap.add_argument("--show-culture-colors", action="store_true",
                    help="color gradient of the dimension under each x-axis (as in the maps)")
    ap.add_argument("--show-sd-range", action="store_true",
                    help="mark the respondent mean and +-1 SD of each index (the Low / Mean / "
                         "High of the SI tables), computed from --country-file")
    ap.add_argument("--sd-range-style", choices=X_REFERENCE_STYLES, default="shade",
                    help="how --show-sd-range is drawn: shade (band and lines), brackets, "
                         "strip or box (both on the culture strip, need --show-culture-colors); "
                         "adds _sdrange / _sdbrackets / _sdstrip / _sdbox to the file name")
    ap.add_argument("--culture-strip-height", type=float, default=None,
                    help="strip height in points, as printed (default: 3.6 with strip/box, else 2.2)")
    return ap.parse_args()


def main():
    args = parse_args()
    set_paper_style()
    df = load_fig3(args.values_file, args.pvalues_file, alpha=args.alpha)

    # respondent mean +- 1 SD per dimension
    x_reference = None
    if args.show_sd_range:
        x_reference = respondent_sd_range(args.country_file)
        for name, ref in x_reference.items():
            print(f"{name}: -1 SD = {ref['low']:.2f}, M = {ref['mean']:.2f}, +1 SD = {ref['high']:.2f}")

    fig = plot_figure3(df, values_to_show=args.values_to_show, level_labels=args.level_labels,
                       bipolar=args.bipolar, nonsignificant_alpha=args.nonsignificant_alpha,
                       show_random=args.show_random, show_culture_colors=args.show_culture_colors,
                       x_reference=x_reference, sd_range_style=args.sd_range_style,
                       culture_strip_height=args.culture_strip_height, font_scale=args.font_scale)

    # PNGs get a title (above the top legend); PDFs (paper) do not
    title = fig.suptitle(TITLE, y=1.0, va="bottom", fontsize=fontsize("figure.titlesize", args.font_scale))
    stem = output_stem(args.out_dir, "pred_supergroups_RQ2-5", args.version)
    if args.show_sd_range:   # one file per style, so they can coexist
        stem = stem.with_name(stem.name + SD_RANGE_SUFFIX[args.sd_range_style])
    for ext in args.ext:
        title.set_visible(ext == "png")
        for path in save_figure(fig, stem, [ext], dpi=600, close=False):
            print("saved", path)


if __name__ == "__main__":
    main()
