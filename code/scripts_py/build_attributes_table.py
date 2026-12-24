#!/usr/bin/env python3
"""SI LaTeX table of the conjoint design (Table A1, si:tbl:attributes).

Attributes, their levels and the network effect each one tests, in the layout
of the other SI tables (A7 build_ame_table.py, A8-A11 build_predprob_tables.py):
Figure 3 order and IDs, shaded group rows. The text is in
code/libs/effects/attributes_table.py. Writes <out-dir>/conjoint_attributes.tex.

Example (from the repository root):
  python code/scripts_py/build_attributes_table.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.effects import attributes_table  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import make_parser  # noqa: E402
from libs.utils.ios import ensure_dir  # noqa: E402


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--out-dir", type=Path, default=paths.ATTRIBUTES_TABLES_DIR,
                    help="folder for the .tex file (default: %(default)s)")
    args = ap.parse_args()

    ensure_dir(args.out_dir)
    fn = args.out_dir / "conjoint_attributes.tex"
    fn.write_text(attributes_table.make_table())
    print("saved", fn)


if __name__ == "__main__":
    main()
