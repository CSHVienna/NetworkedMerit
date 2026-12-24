#!/usr/bin/env python3
r"""SI LaTeX tables: predicted probabilities at Low / Mean / High of each cultural index.

Reads the probabilities from
--values-dir/si_table_<dimension>_predicted_probabilities.csv: one row per
contrast and Low / Mean / High level, unrounded (printed with 3 decimals).
Low / Mean / High are the respondent mean -/+ 1 SD of the index; the headers
show the index values the probabilities were evaluated at (the files'
moderator_value column), and the caption where they sit among the countries
of --country-file

and writes, per dimension, the layouts given in --layouts to --out-dir as
predicted_probabilities_<layout>_<dimension>.tex:

  compact_fig3    (default; in the SI) estimate and SE on one line, rows in
                  Figure 3 order with its IDs, signs and colors
  compact_simple  estimate and SE on one line, no IDs, signs or colors
  og              the original layout: estimate over SE, \multirow signal names

With --grey-nonsignificant the compact_fig3 layout greys the rows whose
interaction is not significant in --pvalues-file (uncorrected p < --alpha, or
Benjamini-Hochberg-adjusted with --bh) and is written as
predicted_probabilities_compact_sig_<dimension>.tex.

Examples (from the repository root):
  python code/scripts_py/build_predprob_tables.py                    # compact_fig3 only
  python code/scripts_py/build_predprob_tables.py --layouts compact_fig3 compact_simple og
"""

import sys
from dataclasses import replace
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.effects import predprob_tables as pt  # noqa: E402
from libs.effects.loaders import respondent_index_stats  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import add_alpha_arg, make_parser  # noqa: E402
from libs.utils.constants import CULTURAL_DIMENSIONS  # noqa: E402
from libs.utils.ios import ensure_dir  # noqa: E402

LAYOUTS = ("compact_fig3", "compact_simple", "og")   # see the docstring


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--values-dir", type=Path, default=paths.PREDPROB_VALUES_DIR,
                    help="folder of the probability files (default: %(default)s)")
    ap.add_argument("--country-file", type=Path, default=paths.FIG3_COUNTRY_FILE,
                    help="country index values with n_respondents, for N, J and the observed range (default: %(default)s)")
    ap.add_argument("--pvalues-file", type=Path, default=paths.FIG3_PVALUES_FILE,
                    help="Figure 3 interaction tests, for --grey-nonsignificant (default: %(default)s)")
    ap.add_argument("--grey-nonsignificant", action="store_true",
                    help="grey the non-significant rows of the Figure 3 version (predicted_probabilities_compact_sig_*.tex)")
    ap.add_argument("--bh", action="store_true",
                    help="with --grey-nonsignificant: significance after Benjamini-Hochberg "
                         "instead of uncorrected p")
    add_alpha_arg(ap)
    ap.add_argument("--layouts", nargs="+", choices=LAYOUTS, default=["compact_fig3"],
                    help="table layouts to write (default: %(default)s)")
    ap.add_argument("--out-dir", type=Path, default=paths.PREDPROB_TABLES_DIR,
                    help="folder for the .tex files (default: %(default)s)")
    args = ap.parse_args()

    values_dir = args.values_dir
    stats = respondent_index_stats(args.country_file, values_dir)
    print(stats.to_string())
    fig3_style, fig3_name, significant = pt.FIG3_STYLE, "compact_fig3", None
    if args.grey_nonsignificant:
        label = "Benjamini--Hochberg-adjusted " if args.bh else ""
        fig3_style = replace(fig3_style, grey_nonsignificant=True, significance_label=label,
                             alpha=args.alpha)
        fig3_name = "compact_sig"
        significant = pt.significance_lookup(args.pvalues_file, args.alpha, use_bh=args.bh)

    ensure_dir(args.out_dir)
    for key, dim in CULTURAL_DIMENSIONS.items():
        st = stats.loc[key]
        tbl = pt.read_values(values_dir, key)
        is_sig = partial(significant, key) if significant else None
        make = {"compact_fig3": lambda: (fig3_name, pt.make_table_compact(key, st, tbl, fig3_style, is_sig)),
                "compact_simple": lambda: ("compact_simple", pt.make_table_compact(key, st, tbl)),
                "og": lambda: ("og", pt.make_table(key, st, tbl))}
        for layout in args.layouts:
            name, tex = make[layout]()
            fn = args.out_dir / f"predicted_probabilities_{name}_{dim.table_key}.tex"
            fn.write_text(tex)
            print("saved", fn)


if __name__ == "__main__":
    main()
