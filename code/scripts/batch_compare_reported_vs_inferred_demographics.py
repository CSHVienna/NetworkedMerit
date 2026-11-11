#!/usr/bin/env python3
"""Contrast self-reported survey demographics with the inferred email metadata.

Compares SD1 (gender), SD4 (country of residence) or SD7 (ethnicity) from the
Qualtrics export with the corresponding-authors email metadata (`country`,
`inferred_gender`, `inferred_race`); see `libs.survey.demographics` for how
responses are linked (exact match of the normalized full name).

The name match is cached in --match-file, one row per (response, candidate),
for the responses passing the filters; it is rebuilt when the survey export or
the filters change, or with --rebuild-match (scans --metadata, a few minutes).
annotate_name_matches.py samples it for a check by hand; pass its output with
--annotation to print the match accuracy next to the metrics.

Writes <out-dir>/<id>_<name>_vs_metadata[_unique].<ext> (reported vs inferred
shares, matched responses only) and, in --tables-dir, ..._metrics.csv
(accuracy, precision, recall, F1; self-report as ground truth; residual
categories such as "Prefer not to disclose" or "Unknown" excluded) and
..._confusion.csv (counts, reported x inferred).

Example (from the repository root):
  python code/scripts/batch_compare_reported_vs_inferred_demographics.py \\
      "data/survey/responses/Perceptions+of+Network+Fairness+(final)_September+9,+2026_20.59.zip" \\
      -q SD4 --finished --top-coverage 1.0 --unique-candidates \\
      --annotation data/survey/respondents_metadata/email_metadata_name_match_annotation_size100.csv
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.survey import demographics as dem  # noqa: E402
from libs.survey.questions import QUALTRICS_COLUMNS, QUESTIONS  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import check_dirs, make_parser  # noqa: E402
from libs.utils.ios import ensure_dir, save_figure  # noqa: E402
from libs.visuals.style import set_paper_style  # noqa: E402
from libs.visuals.survey import grouped_bars  # noqa: E402

SERIES_LABELS = {"survey": "Survey (self-reported)", "metadata": "Email metadata (inferred)"}


def parse_args():
    ap = make_parser(__doc__)
    ap.add_argument("csv_file", nargs="?", type=Path, default=paths.SURVEY_EXPORT,
                    help="survey responses export, .csv or .zip (default: %(default)s)")
    ap.add_argument("-q", "--question", required=True, choices=dem.COMPARED,
                    help="question id: SD1, SD4 or SD7")
    ap.add_argument("--metadata", type=Path, default=paths.TARGETED_METADATA,
                    help="email metadata of the invited authors, read only when the "
                         "match file is (re)built (default: %(default)s)")
    ap.add_argument("--finished", action="store_true",
                    help="keep finished responses (without it: only unfinished ones)")
    ap.add_argument("--max-start-date", default="2026-01-01")
    ap.add_argument("--min-start-date", default=None)
    ap.add_argument("--top-coverage", default=None, type=float, metavar="FRAC",
                    help="plot only: on each side keep the largest categories until they "
                         "cover FRAC (0-1] of it and sum the rest into 'Others' (residual "
                         "categories are never collapsed). Default: all categories")
    ap.add_argument("--title", nargs="?", const="auto", default=None,
                    help="plot title (no value: the question text)")
    ap.add_argument("--ext", nargs="+", default=["pdf"], help="figure formats")
    ap.add_argument("--out-dir", type=Path, default=paths.INFERENCE_PLOTS_DIR,
                    help="folder for the figure (default: %(default)s)")
    ap.add_argument("--tables-dir", type=Path, default=paths.INFERENCE_VALIDATION_DIR,
                    help="folder for the metrics and confusion tables (default: %(default)s)")
    ap.add_argument("--match-dir", type=Path, default=paths.NAME_MATCH_FILE.parent,
                    help=f"folder of the name-match file {paths.NAME_MATCH_FILE.name} "
                         "(default: %(default)s)")
    ap.add_argument("--rebuild-match", action="store_true",
                    help="rebuild the match file even if it is up to date")
    ap.add_argument("--unique-candidates", action="store_true",
                    help="keep only responses whose name has exactly one candidate email "
                         "(no homonyms); adds '_unique' to the file names")
    ap.add_argument("--labels-dir", type=Path, default=paths.LABELS_DIR,
                    help="answer labels <question>.json (default: %(default)s)")
    ap.add_argument("--annotation", type=Path, default=None, metavar="CSV",
                    help="annotation file of annotate_name_matches.py; prints the "
                         "name-match accuracy on the compared responses")
    args = ap.parse_args()
    if args.top_coverage is not None and not 0 < args.top_coverage <= 1:
        ap.error("--top-coverage must be a fraction in (0, 1], e.g. 0.9")
    check_dirs(ap, args, "out_dir", "tables_dir", "match_dir")
    if args.annotation and not args.annotation.is_file():
        ap.error(f"--annotation file not found: {args.annotation}")
    return args


def main():
    args = parse_args()
    set_paper_style()
    q = args.question

    # --- responses, name match and comparison ---------------------------------
    df, question_texts = dem.read_export(args.csv_file)
    finished = int(args.finished)
    df = dem.filter_responses(df, finished, args.max_start_date, args.min_start_date)
    filters = dem.filters_label(finished, args.max_start_date, args.min_start_date)
    match = dem.load_match(df, args.csv_file.name, filters, args.metadata,
                           args.match_dir / paths.NAME_MATCH_FILE.name, args.rebuild_match)
    matched = dem.matched_responses(df, match, args.unique_candidates)
    data, metrics = dem.compare(q, df, matched, args.labels_dir)
    if args.annotation:
        dem.report_match_accuracy(args.annotation, data["response_id"])

    # --- figure ---------------------------------------------------------------
    title = args.title
    if title == "auto":
        parts = str(question_texts[QUALTRICS_COLUMNS[q]]).split(" - ")
        title = (parts[1] if len(parts) > 1 else parts[0]) + " — survey vs. inferred"
    stem = (f"{q}_{QUESTIONS[q].name}_vs_metadata"
            + ("_unique" if args.unique_candidates else ""))
    pct = dem.align_distributions(data["survey"].value_counts(), data["meta"].value_counts(),
                                  args.top_coverage).rename(columns=SERIES_LABELS)
    fig = grouped_bars(pct, title=title, ylabel="Percentage of matched respondents",
                       hatches={})
    for path in save_figure(fig, args.out_dir / stem, args.ext):
        print(f"Saved plot to {path}")

    # --- tables ---------------------------------------------------------------
    ensure_dir(args.tables_dir)
    metrics_path = args.tables_dir / f"{stem}_metrics.csv"
    metrics.to_csv(metrics_path, index=False)
    print(f"Saved metrics to {metrics_path}")
    confusion_path = args.tables_dir / f"{stem}_confusion.csv"
    dem.confusion_counts(data).to_csv(confusion_path)
    print(f"Saved confusion counts to {confusion_path}")


if __name__ == "__main__":
    main()
