#!/usr/bin/env python3
"""Summary of Figure 3: where each line changes with culture, and by how much.

One cell per line (R1+ ... A3--, grouped as in the Figure 3 legend) and
cultural dimension: the change in predicted probability of selection between
two points of the index, in percentage points, colored from blue (lower) to
red (higher) where the interaction is significant, white where it is not.

--range picks the two points:
  sd    respondent mean - 1 SD -> mean + 1 SD (--values-dir; as Results reads Figure 3)
  full  lowest- -> highest-scoring country, the ends of the Figure 3 x-axis
        (--values-file; as Discussion reads it)
Significance is uncorrected p < --alpha (as in the paper; a dagger marks lines
lost after Benjamini-Hochberg), or BH-adjusted p < --alpha with --bh. Both
p-values are read from --pvalues-file (p_value, and q_value: BH over all 80
tests). Both ranges are drawn on one color scale (the largest change of
either), so the figures compare.

Writes <out-dir>/fig3_moderation_summary_<range>[_bh].<ext>.

Example (the four versions, from the repository root):
  python code/scripts_py/plot_AME_culture_summary.py --range sd
  python code/scripts_py/plot_AME_culture_summary.py --range sd --bh
  python code/scripts_py/plot_AME_culture_summary.py --range full
  python code/scripts_py/plot_AME_culture_summary.py --range full --bh
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.effects.moderation import (RANGE_LABELS, change_at_sd, change_full_range,  # noqa: E402
                                     moderation_summary)
from libs.effects.multiple_testing import bh_table  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import add_alpha_arg, add_figure_args, make_parser  # noqa: E402
from libs.utils.ios import save_figure  # noqa: E402
from libs.visuals.multiple_testing import plot_figure3_summary  # noqa: E402
from libs.visuals.style import set_paper_style  # noqa: E402


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--range", choices=list(RANGE_LABELS), required=True,
                    help="sd: respondent mean -/+ 1 SD; full: lowest to highest-scoring country")
    ap.add_argument("--bh", action="store_true",
                    help="significance after Benjamini-Hochberg instead of uncorrected p")
    add_alpha_arg(ap)
    ap.add_argument("--values-dir", type=Path, default=paths.PREDPROB_VALUES_DIR,
                    help="predicted probabilities at respondent mean -/+ 1 SD (default: %(default)s)")
    ap.add_argument("--values-file", type=Path, default=paths.FIG3_VALUES_FILE,
                    help="Figure 3 predicted probabilities, full range (default: %(default)s)")
    ap.add_argument("--pvalues-file", type=Path, default=paths.FIG3_PVALUES_FILE,
                    help="Figure 3 interaction tests (default: %(default)s)")
    add_figure_args(ap, paths.PREDPROB_PLOTS_DIR, version=False)
    args = ap.parse_args()

    # both ranges are read so that every version shares one color scale
    changes = {"sd": change_at_sd(args.values_dir), "full": change_full_range(args.values_file)}
    vmax = max(c["delta"].abs().max() for c in changes.values())
    summary = moderation_summary(changes[args.range], bh_table(args.pvalues_file, args.alpha),
                                 args.alpha, use_bh=args.bh)
    print(f"{int(summary['significant'].sum())} of {len(summary)} cells significant "
          f"({'BH-adjusted' if args.bh else 'uncorrected'} p < {args.alpha})")

    set_paper_style()
    fig = plot_figure3_summary(summary, RANGE_LABELS[args.range], vmax, args.bh, args.alpha)
    stem = args.out_dir / f"fig3_moderation_summary_{args.range}{'_bh' if args.bh else ''}"
    for path in save_figure(fig, stem, args.ext):
        print("saved", path)


if __name__ == "__main__":
    main()
