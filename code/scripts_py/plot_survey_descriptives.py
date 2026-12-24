#!/usr/bin/env python3
"""SI figures of the survey descriptives, from the aggregated SI frequencies.

Reads --frequencies (answer counts of all questions; with several tables, a
question in a later table replaces it in earlier ones) and, for the
respondents-vs-targeted comparisons, --targeted-cache (value counts over all
targeted corresponding authors; made by build_targeted_cache.py).
What each question becomes is set in `libs.survey.questions.QUESTIONS`:

  hbar         SA1                       100% stacked bars of the impact scale
  vbar         SA3, SD2, SD3, SD8, SD9   share of respondents per answer
  vs_targeted  SD1, SD4, SD7             respondents vs targeted authors
  mobility     SD3_SD4                   left country of birth vs arrived from
                                         abroad, per country (--mobility table)

Shares exclude respondents with no recorded answer unless --keep-unanswered;
"-99" (seen but skipped) is kept as "Do not know" (SA) or "No answer" (SD).
Questions missing from the SI table are skipped with a note. Figures go to
<out-dir>/<SA|SD>/<id>_<name>_<kind>.<ext>; the plotted shares to
<tables-dir>/<id>_<name>_<kind>_distribution.csv (mobility: *_table.csv).

Examples (from the repository root):
  python code/scripts_py/plot_survey_descriptives.py                # all available
  python code/scripts_py/plot_survey_descriptives.py SA1 SD2 --ext pdf png
  python code/scripts_py/plot_survey_descriptives.py --title --ext png   # titled previews
  python code/scripts_py/plot_survey_descriptives.py SD3_SD4 --mobility-sideways --mobility-others
"""

import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.survey import descriptives as sd  # noqa: E402
from libs.survey.questions import MOBILITY, QUESTIONS, file_stem  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import add_figure_args, make_parser  # noqa: E402
from libs.utils.ios import save_figure  # noqa: E402
from libs.visuals import survey as plots  # noqa: E402
from libs.visuals.style import set_paper_style  # noqa: E402


def parse_args():
    ap = make_parser(__doc__)
    ap.add_argument("questions", nargs="*", metavar="QID",
                    help=f"questions to plot (default: all of {', '.join([*QUESTIONS, MOBILITY])} "
                         "present in the SI tables)")
    ap.add_argument("--frequencies", type=Path, nargs="+", default=[paths.SI_FREQUENCIES],
                    help="SI frequency table(s) (default: %(default)s)")
    ap.add_argument("--mobility", type=Path, default=paths.SI_MOBILITY,
                    help=f"per-country mobility table for {MOBILITY} (default: %(default)s)")
    ap.add_argument("--mobility-top", type=int, default=25,
                    help=f"countries shown in {MOBILITY} (most movers first)")
    ap.add_argument("--mobility-others", action="store_true",
                    help=f'sum the remaining countries in {MOBILITY} into "Others"')
    ap.add_argument("--mobility-sideways", action="store_true",
                    help=f"draw {MOBILITY} as back-to-back horizontal bars")
    ap.add_argument("--mobility-annotate", nargs="+", default=[], metavar="COUNTRY",
                    help=f"label the net of these countries in the vertical {MOBILITY} bars, "
                         'named as in the plot (e.g. "United States" Italy)')
    ap.add_argument("--targeted-cache", type=Path, default=paths.TARGETED_CACHE,
                    help="targeted-population value counts (default: %(default)s)")
    ap.add_argument("--keep-unanswered", action="store_true",
                    help='include respondents with no recorded answer ("No answer")')
    ap.add_argument("--title", action="store_true", help="add the question as title")
    ap.add_argument("--no-csv", action="store_true",
                    help="only save the figures, not the tables of plotted shares")
    ap.add_argument("--tables-dir", type=Path, default=paths.DESCRIPTIVES_DIR,
                    help="folder for the *_distribution.csv / *_table.csv tables "
                         "(default: %(default)s)")
    add_figure_args(ap, paths.DESCRIPTIVES_PLOTS_DIR, version=False)
    args = ap.parse_args()
    unknown = set(args.questions) - set(QUESTIONS) - {MOBILITY}
    if unknown:
        ap.error(f"unknown question(s): {', '.join(sorted(unknown))}")
    return args


def plot_question(freq, qid, args):
    """Figure, plotted shares and sample size of one question."""
    spec = QUESTIONS[qid] if args.title else replace(QUESTIONS[qid], title=None)
    if spec.kind == "hbar":
        pct, size = sd.item_shares(freq, qid, spec, args.keep_unanswered)
        fig = plots.stacked_hbar(pct, title=spec.title)
    elif spec.kind == "vbar":
        pct, size = sd.answer_shares(freq, qid, spec, args.keep_unanswered)
        fig = plots.bars(pct, title=spec.title, diverging=spec.order == "likert")
    else:
        pct, note, size = sd.respondents_vs_targeted(freq, qid, spec, args.keep_unanswered,
                                                     args.targeted_cache)
        title = spec.title and f"{spec.title} — respondents vs. targeted"
        fig = plots.grouped_bars(pct, title=title, note=note)
    return fig, pct, size


def plot_mobility(args):
    """Mobility figure (vertical or back-to-back bars) and its table."""
    mob = sd.load_mobility(args.mobility)
    for c in set(args.mobility_annotate) - set(mob["country"]):
        print(f"--mobility-annotate: {c!r} is not a country in the plot")
    if args.mobility_sideways:
        fig = plots.mobility_butterfly(mob, top=args.mobility_top, others=args.mobility_others)
    else:
        fig = plots.mobility_bars(mob, top=args.mobility_top, others=args.mobility_others,
                                  annotate=set(args.mobility_annotate))
    movers = int(mob["left_country_of_birth"].sum())
    size = f"{movers:,} of {int(mob['born_n'].sum()):,} respondents live abroad"
    return fig, mob.sort_values("net", ascending=False), size


def main():
    args = parse_args()
    set_paper_style()
    if not args.no_csv:
        args.tables_dir.mkdir(parents=True, exist_ok=True)

    # --- one figure per question ------------------------------------------------
    qids = [q for q in args.questions or list(QUESTIONS) if q != MOBILITY]
    if qids:   # the mobility plot alone needs no frequency table
        freq = sd.load_frequencies(*args.frequencies)
        available = sd.available_questions(freq)
    for qid in qids:
        if qid not in available:
            print(f"skip {qid}: not in {', '.join(p.name for p in args.frequencies)}")
            continue
        try:
            fig, pct, size = plot_question(freq, qid, args)
        except ValueError as err:
            print(f"skip {qid}: {err}")
            continue
        stem = args.out_dir / qid[:2] / file_stem(qid)
        written = save_figure(fig, stem, args.ext)
        if not args.no_csv:   # plotted shares (%), for the SI text
            table = pct.rename("pct") if isinstance(pct, pd.Series) else pct
            table.round(2).to_csv(args.tables_dir / f"{stem.name}_distribution.csv",
                                  index_label="item" if QUESTIONS[qid].kind == "hbar" else "answer")
        print(f"{qid}: {size} -> {', '.join(map(str, written))}")

    # --- mobility (country of birth vs residence) ----------------------------------
    if MOBILITY in args.questions or not args.questions:
        if not args.mobility.exists():
            print(f"skip {MOBILITY}: {args.mobility} not found")
            return
        fig, table, size = plot_mobility(args)
        kind = "butterfly" if args.mobility_sideways else "vbar"
        stem = args.out_dir / "SD" / f"{MOBILITY}_mobility_{kind}"
        written = save_figure(fig, stem, args.ext)
        if not args.no_csv:   # all countries, short names
            table.to_csv(args.tables_dir / f"{stem.name}_table.csv", index=False)
        print(f"{MOBILITY}: {size} -> {', '.join(map(str, written))}")


if __name__ == "__main__":
    main()
