#!/usr/bin/env python3
"""Figure 2: forest plot of the overall average marginal effects (AME).

Reads --input (results/pre/ame/fig2.csv) and writes
<out-dir>/ame_plot_overall[_v<version>][_ids].<ext>; with --signal-ids each
signal name carries its Figure 3 ID ("R1: Broker advantage") and the file
name ends in _ids. PNGs get a title, PDFs do not.

Example (paper figure, from the repository root):
  python code/scripts_py/plot_AME_overall.py --version 3
  python code/scripts_py/plot_AME_overall.py --version 3 --signal-ids --ext pdf png
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.effects.loaders import load_fig2  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import add_figure_args, make_parser  # noqa: E402
from libs.utils.ios import output_stem, save_figure  # noqa: E402
from libs.visuals.ame_forest_plot import TITLE, plot_ame_forest  # noqa: E402
from libs.visuals.style import set_paper_style  # noqa: E402


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--input", type=Path, default=paths.FIG2_FILE,
                    help="AME table (default: %(default)s)")
    ap.add_argument("--signal-ids", action="store_true",
                    help='prefix each signal with its Figure 3 ID ("R1: Broker advantage"); adds _ids')
    add_figure_args(ap, paths.AME_PLOTS_DIR)
    args = ap.parse_args()

    set_paper_style()
    df = load_fig2(args.input)
    stem = output_stem(args.out_dir, "ame_plot_overall", args.version)
    if args.signal_ids:
        stem = stem.with_name(stem.name + "_ids")
    for ext in args.ext:
        fig, _ = plot_ame_forest(df, group_legend=True, signal_ids=args.signal_ids)   # full width, printed size
        if ext == "png":   # titled preview; PDFs (paper) stay untitled
            fig.suptitle(TITLE, y=1.02)
        for path in save_figure(fig, stem, [ext]):
            print("saved", path)


if __name__ == "__main__":
    main()
