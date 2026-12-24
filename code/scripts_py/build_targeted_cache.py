#!/usr/bin/env python3
"""Value counts over every targeted corresponding author (run once, before run_all.sh).

Streams the (non-public) email metadata --metadata, the list the survey invitation
went to, and counts every value of inferred_gender, affiliation country and
inferred_race (missing values included). Writes --out with columns
attr, value, counts.

run_all.sh does not run this script: it reads --out as an input (default in
results/pre/emails_summary/), for the respondents-vs-targeted figures SD1, SD4 and
SD7 (plot_survey_descriptives.py --targeted-cache). Rerun it only when the email
metadata changes.

Example (from the repository root):
  python code/scripts_py/build_targeted_cache.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.survey import descriptives as sd  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import make_parser  # noqa: E402


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--metadata", type=Path, default=paths.TARGETED_METADATA,
                    help="email metadata, a .tar.gz holding one CSV (default: %(default)s)")
    ap.add_argument("--out", type=Path, default=paths.TARGETED_CACHE,
                    help="value counts, attr / value / counts (default: %(default)s)")
    args = ap.parse_args()

    table = sd.build_targeted_cache(args.metadata, out=args.out)
    print(table.groupby("attr")["counts"].sum().to_string())
    print("saved", args.out)


if __name__ == "__main__":
    main()
