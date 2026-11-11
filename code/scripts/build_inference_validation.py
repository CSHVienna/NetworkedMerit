#!/usr/bin/env python3
"""Validation of the inferred demographics of the targeted authors (SI).

Reads only aggregated inputs: the metrics and confusion tables written by
batch_compare_reported_vs_inferred_demographics.py (SD1, SD4, SD7, with and
without --unique-candidates) in --tables-dir, and the labels of the
hand-checked name matches (--annotation). Writes to --tables-dir

  validation_match_verification.csv         share of correct links
  validation_agreement_summary.csv          accuracy, kappa, baseline, F1
  validation_shares_reported_vs_inferred.csv  reported vs inferred shares
  validation_shares_tvd.csv                 total variation distance

and to --out-dir the figures validation_accuracy, validation_confusion_SD1_SD7,
validation_country_precision_recall and validation_shares_reported_vs_inferred.
The numbers for the paper are in code/notebooks/4_inference_validation.ipynb.

Example (from the repository root):
  python code/scripts/build_inference_validation.py
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.survey import validation as val  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import make_parser  # noqa: E402
from libs.utils.ios import ensure_dir, save_figure  # noqa: E402
from libs.visuals import validation as plots  # noqa: E402
from libs.visuals.style import set_paper_style  # noqa: E402

GENDER_ROWS, GENDER_COLS = ["Female", "Male", "Non-binary"], ["Female", "Male", "Unknown"]
ETHNICITY = ["White/Caucasian", "Asian", "Hispanic/Latino", "Black"]


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--tables-dir", type=Path, default=paths.INFERENCE_VALIDATION_DIR,
                    help="comparison tables in, validation tables out (default: %(default)s)")
    ap.add_argument("--annotation", type=Path,
                    default=paths.RESPONDENTS_METADATA_DIR / "email_metadata_name_match_annotation_size100.csv",
                    help="labels of the hand-checked matches (default: %(default)s)")
    ap.add_argument("--main-sample", choices=list(val.SAMPLES), default=val.MAIN_SAMPLE,
                    help="sample quoted in the paper (default: %(default)s)")
    ap.add_argument("--min-country-n", type=int, default=20,
                    help="countries with fewer respondents are left out of the "
                         "precision/recall figure")
    ap.add_argument("--top-countries", type=int, default=12,
                    help="countries shown in the share comparison, the rest as Others")
    ap.add_argument("--out-dir", type=Path, default=paths.INFERENCE_PLOTS_DIR,
                    help="folder for the figures (default: %(default)s)")
    ap.add_argument("--ext", nargs="+", default=["pdf"], help="figure formats")
    args = ap.parse_args()
    main_sample, tables = args.main_sample, ensure_dir(args.tables_dir)
    set_paper_style()

    # --- inputs ----------------------------------------------------------------
    metrics, confusion, samples = val.load_comparison_tables(tables)
    if main_sample not in samples:
        sys.exit(f"no complete set of comparison tables for the {main_sample!r} sample")
    ann = val.load_annotation(args.annotation)

    # --- tables ----------------------------------------------------------------
    verification = val.verification_table(ann)
    summary = val.agreement_table(metrics, confusion, samples)
    shares = {q: val.share_table(confusion[(q, main_sample)],
                                 top=args.top_countries if q == "SD4" else None)
              for q in val.QUESTIONS}
    tvds = val.tvd_table(confusion, samples)
    verification.to_csv(tables / "validation_match_verification.csv", index=False)
    summary.to_csv(tables / "validation_agreement_summary.csv", index=False)
    pd.concat({f"{q} {val.QUESTIONS[q]}": t for q, t in shares.items()}).to_csv(
        tables / "validation_shares_reported_vs_inferred.csv")
    tvds.to_csv(tables / "validation_shares_tvd.csv", index=False)
    print(summary.round(3).to_string(index=False))

    # --- figures ---------------------------------------------------------------
    gender = confusion[("SD1", main_sample)].reindex(index=GENDER_ROWS, columns=GENDER_COLS,
                                                     fill_value=0)
    ethnicity = confusion[("SD7", main_sample)].reindex(index=ETHNICITY, columns=ETHNICITY,
                                                        fill_value=0)
    countries, _ = val.country_precision_recall(metrics[("SD4", main_sample)], args.min_country_n)
    figures = {
        "validation_accuracy": plots.plot_accuracy(summary, samples, main_sample),
        "validation_confusion_SD1_SD7": plots.plot_confusions(gender, ethnicity),
        "validation_country_precision_recall": plots.plot_country_precision_recall(countries),
        "validation_shares_reported_vs_inferred": plots.plot_share_differences(shares),
    }
    for name, fig in figures.items():
        for path in save_figure(fig, args.out_dir / name, args.ext, dpi=None):
            print("saved", path)


if __name__ == "__main__":
    main()
