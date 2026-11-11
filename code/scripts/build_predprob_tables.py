#!/usr/bin/env python3
"""SI LaTeX tables: predicted probabilities at Low / Mean / High of each cultural index.

Low / Mean / High are the respondent mean -/+ 1 SD of the index (each country
weighted by its respondents, from --country-file); their values go into the
column headers. Reads the probabilities from
--values-dir/si_table_<dimension>_predicted_probabilities.csv: one row per
contrast and level, unrounded (printed with 3 decimals); the headers show the
index values the probabilities were evaluated at (its moderator_value column)

and writes three versions per dimension to --out-dir:

  predicted_probabilities_<dimension>.tex               original layout
  predicted_probabilities_compact_<dimension>.tex       estimate and SE on one line
  predicted_probabilities_compact_fig3_<dimension>.tex  compact, in Figure 3 order
                                                         with its IDs, signs and colors

With --grey-nonsignificant the last one greys the rows whose interaction is
not significant in --pvalues-file (build_multiple_testing.py) and is written
as predicted_probabilities_compact_sig_<dimension>.tex. Explained in code/notebooks/6_predprob_tables.ipynb.

Example (from the repository root):
  python code/scripts/build_predprob_tables.py
"""

import sys
from dataclasses import replace
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.effects import predprob_tables as pt  # noqa: E402
from libs.effects.loaders import respondent_index_stats  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import make_parser  # noqa: E402
from libs.utils.constants import CULTURAL_DIMENSIONS  # noqa: E402
from libs.utils.ios import ensure_dir  # noqa: E402


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--values-dir", type=Path, default=paths.PREDPROB_VALUES_DIR,
                    help="folder of the probability files (default: %(default)s)")
    ap.add_argument("--country-file", type=Path, default=paths.FIG3_COUNTRY_FILE,
                    help="country index values with n_respondents (default: %(default)s)")
    ap.add_argument("--pvalues-file", type=Path, default=paths.FIG3_PVALUES_BH_FILE,
                    help="corrected p-values, for --grey-nonsignificant (default: %(default)s)")
    ap.add_argument("--grey-nonsignificant", action="store_true",
                    help="grey the non-significant rows of the Figure 3 version (predicted_probabilities_compact_sig_*.tex)")
    ap.add_argument("--significance-column", choices=("p", "p_bh"), default="p",
                    help="p (uncorrected, as in Figure 3) or p_bh (Benjamini-Hochberg)")
    ap.add_argument("--alpha", type=float, default=0.05, help="significance threshold")
    ap.add_argument("--out-dir", type=Path, default=paths.PREDPROB_TABLES_DIR,
                    help="folder for the .tex files (default: %(default)s)")
    args = ap.parse_args()

    values_dir = args.values_dir
    stats = respondent_index_stats(args.country_file)
    # headers: the index values the probabilities were evaluated at
    stats = stats.apply(lambda st: pt.moderator_stats(values_dir, st.name, st), axis=1)
    print(stats.to_string())
    style, suffix, significant = pt.FIG3_STYLE, "compact_fig3", None
    if args.grey_nonsignificant:
        label = "Benjamini--Hochberg-adjusted " if args.significance_column == "p_bh" else ""
        style = replace(style, grey_nonsignificant=True, significance_label=label, alpha=args.alpha)
        suffix = "compact_sig"
        significant = pt.significance_lookup(args.pvalues_file, args.significance_column, args.alpha)

    ensure_dir(args.out_dir)
    for key, dim in CULTURAL_DIMENSIONS.items():
        st = stats.loc[key]
        tbl = pt.read_values(values_dir, key)
        is_sig = partial(significant, key) if significant else None
        tables = {
            "": pt.make_table(key, st, tbl),
            "_compact": pt.make_table_compact(key, st, tbl),
            f"_{suffix}": pt.make_table_compact(key, st, tbl, style, is_sig),
        }
        for tag, tex in tables.items():
            fn = args.out_dir / f"predicted_probabilities{tag}_{dim.table_key}.tex"
            fn.write_text(tex)
            print("saved", fn)


if __name__ == "__main__":
    main()
