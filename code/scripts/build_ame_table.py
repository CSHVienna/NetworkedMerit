#!/usr/bin/env python3
"""SI LaTeX table of the base model (Table A7, tab:si:tbl:base_ames).

Average marginal effects with their cluster-robust SE and p-value per contrast
(--ames-file) and the model summary (--summary-file), in the layout of the
compact predicted-probability tables (A8-A11, build_predprob_tables.py).
Writes <out-dir>/average_marginal_effects_base.tex.

The default inputs are provisional (results/_provisional/): typed in from
Table A7 itself, to be replaced by the model export.

Example (from the repository root):
  python code/scripts/build_ame_table.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.effects import ame_tables  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import make_parser  # noqa: E402
from libs.utils.ios import ensure_dir  # noqa: E402


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--ames-file", type=Path, default=paths.BASE_AMES_FILE,
                    help="AME, SE and p per contrast (default: %(default)s)")
    ap.add_argument("--summary-file", type=Path, default=paths.BASE_MODEL_SUMMARY_FILE,
                    help="model summary statistics (default: %(default)s)")
    ap.add_argument("--out-dir", type=Path, default=paths.AME_TABLES_DIR,
                    help="folder for the .tex file (default: %(default)s)")
    args = ap.parse_args()

    tex = ame_tables.make_table(ame_tables.read_ames(args.ames_file),
                                ame_tables.read_summary(args.summary_file))
    ensure_dir(args.out_dir)
    fn = args.out_dir / "average_marginal_effects_base.tex"
    fn.write_text(tex)
    print("saved", fn)


if __name__ == "__main__":
    main()
