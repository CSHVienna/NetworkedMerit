#!/usr/bin/env python3
"""Benjamini-Hochberg correction of the 80 interaction tests behind Figure 3.

BH is applied within each cultural dimension (20 tests each); it changes no
estimate, only the threshold. p-values are recomputed exactly from z (the
file's p is rounded). Writes --out (one row per dimension x line: p, p_bh,
status) and <plots-dir>/fig3_pvalues_bh.<ext> (a grid of all tests).
Explained in code/notebooks/5_multiple_testing.ipynb.

Example (from the repository root):
  python code/scripts/build_multiple_testing.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.effects.contrasts import line_order  # noqa: E402
from libs.effects.loaders import PANEL_LABELS  # noqa: E402
from libs.effects.multiple_testing import OUTPUT_COLUMNS, bh_summary, bh_table  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import make_parser  # noqa: E402
from libs.utils.ios import ensure_dir, save_figure  # noqa: E402
from libs.visuals.multiple_testing import plot_pvalue_grid  # noqa: E402
from libs.visuals.style import set_paper_style  # noqa: E402


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--pvalues-file", type=Path, default=paths.FIG3_PVALUES_FILE,
                    help="Figure 3 interaction tests (default: %(default)s)")
    ap.add_argument("--alpha", type=float, default=0.05, help="significance threshold")
    ap.add_argument("--out", type=Path, default=paths.FIG3_PVALUES_BH_FILE,
                    help="table of corrected p-values (default: %(default)s)")
    ap.add_argument("--plots-dir", type=Path, default=paths.PREDPROB_PLOTS_DIR,
                    help="folder for fig3_pvalues_bh.<ext> (default: %(default)s)")
    ap.add_argument("--ext", nargs="+", default=["pdf"], help="figure formats")
    args = ap.parse_args()

    df = bh_table(args.pvalues_file, args.alpha)
    ensure_dir(args.out.parent)
    df[OUTPUT_COLUMNS].to_csv(args.out, index=False)
    print(bh_summary(df).to_string(), "\nsaved", args.out)

    set_paper_style()
    fig = plot_pvalue_grid(df, line_order(), list(PANEL_LABELS.values()))
    for path in save_figure(fig, args.plots_dir / "fig3_pvalues_bh", args.ext, dpi=None):
        print("saved", path)


if __name__ == "__main__":
    main()
