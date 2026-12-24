#!/usr/bin/env python3
"""Uncorrected and Benjamini-Hochberg-adjusted p-values of the 80 Figure 3 tests.

A grid of all interaction tests (line x cultural dimension), each cell
"uncorrected p / BH-adjusted p" and shaded by status: significant after BH,
lost after BH, or not significant. Both p-values are read from --pvalues-file
(p_value, and q_value: BH over all 80 tests). Prints the number of significant
lines per dimension and writes <out-dir>/fig3_pvalues_bh.<ext>. Explained in
code/notebooks/5_multiple_testing.ipynb.

Example (from the repository root):
  python code/scripts_py/plot_pvalues_bh.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.effects.multiple_testing import bh_summary, bh_table  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import add_alpha_arg, add_figure_args, make_parser  # noqa: E402
from libs.utils.ios import save_figure  # noqa: E402
from libs.visuals.multiple_testing import plot_pvalue_grid  # noqa: E402
from libs.visuals.style import set_paper_style  # noqa: E402


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--pvalues-file", type=Path, default=paths.FIG3_PVALUES_FILE,
                    help="Figure 3 interaction tests (default: %(default)s)")
    add_alpha_arg(ap)
    add_figure_args(ap, paths.PREDPROB_PLOTS_DIR, version=False)
    args = ap.parse_args()

    df = bh_table(args.pvalues_file, args.alpha)
    print(bh_summary(df).to_string())

    set_paper_style()
    fig = plot_pvalue_grid(df)
    for path in save_figure(fig, args.out_dir / "fig3_pvalues_bh", args.ext):
        print("saved", path)


if __name__ == "__main__":
    main()
