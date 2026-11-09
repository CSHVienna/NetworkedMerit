#!/usr/bin/env python3
"""Plot the survey descriptives (SI figures) from the aggregated SI frequencies.

Reads results/tables/respondents_metadata_aggregated/
SI_counts_descriptives_N5883.csv (answer counts of all questions; pass other SI
tables with --frequencies, a question in a later table replacing it in the
earlier ones) and, for the respondents-vs-targeted comparisons,
results/tables/emails_summary/targeted_distributions_cache.csv (value counts
over all targeted corresponding authors; rebuild it with --build-targeted-cache).

What each question becomes is set in `QUESTIONS`:

  hbar         SA1                       100% stacked bars of the impact scale
  vbar         SA3, SD2, SD3, SD8, SD9   share of respondents per answer
  vs_targeted  SD1, SD4, SD7             respondents vs targeted authors
  mobility     SD3_SD4                   left country of birth vs arrived from
                                         abroad, per country (--mobility table)

Shares exclude respondents with no recorded answer ("No answer" rows) unless
--keep-unanswered; "-99" (seen but skipped) is kept as "Do not know" (SA) or
"No answer" (SD). Questions missing from the SI table are skipped with a note.
Country answers (SD3, SD4, SD3_SD4) use short names ("United States", "Iran").
Figures go to <out-dir>/<SA|SD>/<id>_<name>_<kind>.<ext> (default out-dir:
plots/descriptives); the plotted shares go to
<table-dir>/<id>_<name>_<kind>_distribution.csv (default table-dir:
results/tables/descriptives; the mobility table is *_table.csv).

Examples:
  python code/scripts/plot_survey_descriptives.py                # all available
  python code/scripts/plot_survey_descriptives.py SA1 SD2 --ext pdf png
  python code/scripts/plot_survey_descriptives.py --title --ext png   # titled previews
  python code/scripts/plot_survey_descriptives.py SD1 SD4 SD7 --frequencies \
      results/tables/respondents_metadata_aggregated/<other_SI_table>.csv
  python code/scripts/plot_survey_descriptives.py SD3_SD4 --mobility-top 30
  python code/scripts/plot_survey_descriptives.py SD3_SD4 --mobility-sideways --mobility-others
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.country import short_name  # noqa: E402
from libs.survey import descriptives as sd  # noqa: E402
from libs.visuals import survey as plots  # noqa: E402


@dataclass(frozen=True)
class Question:
    """How to plot one survey question.

    kind:   "hbar" | "vbar" | "vs_targeted"
    name:   short name used in the file name
    title:  plot title (shown with --title; None = no title)
    order:  answer order: "labels" (data/survey/labels/<id>.json), "likert"
            (`sd.LIKERT_IMPACT`, drawn with the diverging palette), "numeric",
            "frequency" or None
    top_coverage: keep the largest answers covering this share, rest -> "Others"
    target: targeted attribute compared against (kind "vs_targeted")
    countries: answers are countries -> shown with their short names
    """
    kind: str
    name: str
    title: str | None
    order: str | None = "labels"
    top_coverage: float | None = None
    target: str | None = None
    countries: bool = False


QUESTIONS = {
    "SA1": Question("hbar", "success_factors_hiring",
                    "Perceived impact on success in academic hiring", order="likert"),
    "SA3": Question("vbar", "network_impact_career",
                    "Have your personal and academic networks had an impact on "
                    "your academic career?", order="likert"),
    "SD1": Question("vs_targeted", "gender",
                    "To which of the following genders do you identify the most?",
                    order="frequency", target="inferred_gender"),
    "SD2": Question("vbar", "birth_year", "In what year were you born?",
                    order="numeric"),
    "SD3": Question("vbar", "country_born", "In which country were you born?",
                    order="frequency", top_coverage=0.6, countries=True),
    "SD4": Question("vs_targeted", "country_residence",
                    "In which country do you currently live?",
                    order="frequency", top_coverage=0.6, target="country",
                    countries=True),
    "SD7": Question("vs_targeted", "ethnicity",
                    "Which of the following categories do you identify with?",
                    order="frequency", target="inferred_race"),
    "SD8": Question("vbar", "financial_situation",
                    "How do you feel about your financial situation?"),
    "SD9": Question("vbar", "parents_higher_education",
                    "Did either of your parents complete higher education? "
                    "(e.g., university)"),
}

# Per-country mobility table (born_n, resident_n, left_country_of_birth,
# arrived_from_abroad, net), plotted as pseudo-question MOBILITY.
MOBILITY = "SD3_SD4"
MOBILITY_TABLE = (sd.TABLES_DIR / "respondents_metadata_aggregated"
                  / "SI_mobility_SD3_birth_vs_SD4_residence_N5883.csv")

# "-99" label per question family (SA: impact scale; SD: demographics).
SKIPPED = {"SA": "Do not know", "SD": "No answer"}
FILE_SUFFIX = {"hbar": "hbar", "vbar": "vbar", "vs_targeted": "respondents_vs_targeted"}


def _order(qid: str, spec: Question):
    if spec.order == "labels":
        return sd.label_order(qid)
    if spec.order == "likert":
        return sd.LIKERT_IMPACT
    return spec.order


def _counts(freq, qid: str, keep_unanswered: bool) -> pd.DataFrame:
    """Items x answers counts with "-99" relabelled."""
    skipped = sd.skipped_label(qid, default=SKIPPED[qid[:2]])
    return sd.question_counts(freq, qid, code_labels={sd.SKIPPED_CODE: skipped},
                              keep_unanswered=keep_unanswered)


def _answers(freq, qid: str, spec: Question,
             keep_unanswered: bool) -> tuple[pd.Series, int, bool]:
    """Counts of a single-item question, their denominator and multi-select flag.

    Multi-select shares are over all respondents (they may add up to >100%).
    """
    counts = _counts(freq, qid, keep_unanswered).iloc[0]
    if spec.countries:
        counts = sd.short_country_names(counts)
    multi = sd.is_multi_select(freq, qid)
    base = sd.n_respondents(freq, qid) if multi else int(counts.sum())
    if multi:
        sd.check_multi_select(counts, base)
    return counts, base, multi


def plot_hbar(freq, qid, spec, keep_unanswered=False):
    counts = sd.order_answers(_counts(freq, qid, keep_unanswered).T, _order(qid, spec)).T
    pct = counts.div(counts.sum(axis=1), axis=0) * 100
    fig = plots.stacked_hbar(pct, title=spec.title)
    return fig, pct, f"n = {int(counts.sum(axis=1).max())} per item (max)"


def plot_vbar(freq, qid, spec, keep_unanswered=False):
    counts, base, _ = _answers(freq, qid, spec, keep_unanswered)
    pct = sd.shares(sd.order_answers(counts, _order(qid, spec)), base)
    if spec.top_coverage:
        pct = sd.collapse_tail(pct.to_frame("pct"), spec.top_coverage)["pct"]
    fig = plots.bars(pct, title=spec.title, diverging=spec.order == "likert")
    return fig, pct, f"n = {base}"


def plot_vs_targeted(freq, qid, spec, keep_unanswered=False,
                     targeted_cache=sd.TARGETED_CACHE):
    respondents, base, multi = _answers(freq, qid, spec, keep_unanswered)
    targeted = sd.harmonize_targeted(sd.load_targeted(spec.target, targeted_cache),
                                     spec.target)
    n_targeted = int(targeted.sum())
    groups = {f"Respondents (N={base:,})": sd.shares(respondents, base),
              f"Targeted authors (N={n_targeted:,})": sd.shares(targeted)}
    pct = sd.order_answers(pd.DataFrame(groups).fillna(0), _order(qid, spec))
    if spec.top_coverage:
        pct = sd.collapse_tail(pct, spec.top_coverage)

    # Multi-select shares are not a distribution: compare the selections instead.
    jsd, tvd = sd.divergence(*(pct[c] for c in pct.columns))
    note = f"Jensen–Shannon divergence {jsd:.3f} bits · total variation {tvd:.3f}"
    if multi:
        note += " (over selections)"
    title = spec.title and f"{spec.title} — respondents vs. targeted"  # None: no title
    fig = plots.grouped_bars(pct, title=title,
                             note=note)
    return fig, pct, f"{base:,} respondents vs {n_targeted:,} targeted"


def plot_mobility(path, top=25, others=False, sideways=False, annotate=()):
    """Mobility bars (vertical, or back-to-back with ``sideways``), countries
    under their short names. Vertical bars print the net of the ``annotate``
    countries (names as in the plot) beside their diamond."""
    mob = pd.read_csv(path)
    mob["country"] = mob["country"].map(short_name)
    mob = mob.groupby("country", as_index=False, sort=False).sum()   # merged variants
    for c in set(annotate) - set(mob["country"]):
        print(f"--mobility-annotate: {c!r} is not a country in the plot")
    if sideways:
        fig = plots.mobility_butterfly(mob, top=top, others=others)
    else:
        fig = plots.mobility_bars(mob, top=top, others=others,
                                  annotate=set(annotate))
    movers = int(mob["left_country_of_birth"].sum())
    size = f"{movers:,} of {int(mob['born_n'].sum()):,} respondents live abroad"
    return fig, mob.sort_values("net", ascending=False), size


PLOTTERS = {"hbar": plot_hbar, "vbar": plot_vbar, "vs_targeted": plot_vs_targeted}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("questions", nargs="*", metavar="QID",
                    help=f"questions to plot (default: all of "
                         f"{', '.join([*QUESTIONS, MOBILITY])} present in the SI tables)")
    ap.add_argument("--frequencies", type=Path, nargs="+", default=[sd.SI_FREQUENCIES],
                    help="SI frequency table(s); later tables override earlier "
                         "ones per question")
    ap.add_argument("--mobility", type=Path, default=MOBILITY_TABLE,
                    help=f"per-country mobility table ({MOBILITY})")
    ap.add_argument("--mobility-top", type=int, default=25,
                    help=f"countries shown in {MOBILITY} (most movers first)")
    ap.add_argument("--mobility-others", action="store_true",
                    help=f'sum the remaining countries in {MOBILITY} into "Others"')
    ap.add_argument("--mobility-sideways", action="store_true",
                    help=f"draw {MOBILITY} as back-to-back horizontal bars")
    ap.add_argument("--mobility-annotate", nargs="+", default=[], metavar="COUNTRY",
                    help=f"label the net of these countries in the vertical {MOBILITY} "
                         'bars, named as in the plot (e.g. "United States" Italy)')
    ap.add_argument("--targeted-cache", type=Path, default=sd.TARGETED_CACHE,
                    help="targeted-population value counts")
    ap.add_argument("--build-targeted-cache", action="store_true",
                    help="rebuild --targeted-cache from the email-metadata tarball "
                         f"({sd.TARGETED_METADATA.relative_to(sd.ROOT)}) first")
    ap.add_argument("--keep-unanswered", action="store_true",
                    help='include respondents with no recorded answer ("No answer")')
    ap.add_argument("--title", action="store_true", help="add the question as title")
    ap.add_argument("--no-csv", action="store_true",
                    help="only save the figures, not the *_distribution.csv tables "
                         "(plotted shares, one per question)")
    ap.add_argument("--table-dir", type=Path, default=sd.DESCRIPTIVES_TABLES,
                    help="folder for the *_distribution.csv / *_table.csv tables")
    ap.add_argument("--ext", nargs="+", default=["pdf"], help="figure formats")
    ap.add_argument("--out-dir", type=Path,
                    default=sd.ROOT / "plots" / "descriptives")
    args = ap.parse_args()

    unknown = set(args.questions) - set(QUESTIONS) - {MOBILITY}
    if unknown:
        ap.error(f"unknown question(s): {', '.join(sorted(unknown))}")
    if args.build_targeted_cache:
        sd.build_targeted_cache(out=args.targeted_cache)
        print(f"Rebuilt {args.targeted_cache}")

    if not args.no_csv:
        args.table_dir.mkdir(parents=True, exist_ok=True)

    qids = [q for q in args.questions or list(QUESTIONS) if q != MOBILITY]
    if qids:   # the mobility plot alone needs no frequency table
        freq = sd.load_frequencies(*args.frequencies)
        available = sd.available_questions(freq)
    for qid in qids:
        spec = QUESTIONS[qid]
        if qid not in available:
            print(f"skip {qid}: not in {', '.join(p.name for p in args.frequencies)}")
            continue
        kwargs = {"targeted_cache": args.targeted_cache} if spec.kind == "vs_targeted" else {}
        if not args.title:
            spec = replace(spec, title=None)
        try:
            fig, pct, size = PLOTTERS[spec.kind](freq, qid, spec,
                                                 args.keep_unanswered, **kwargs)
        except ValueError as err:
            print(f"skip {qid}: {err}")
            continue
        stem = args.out_dir / qid[:2] / f"{qid}_{spec.name}_{FILE_SUFFIX[spec.kind]}"
        paths = plots.save(fig, stem, args.ext)
        if not args.no_csv:   # plotted shares (%), for the SI text
            table = pct.rename("pct") if isinstance(pct, pd.Series) else pct
            table.round(2).to_csv(args.table_dir / f"{stem.name}_distribution.csv",
                                index_label="item" if spec.kind == "hbar" else "answer")
        print(f"{qid}: {size} -> {', '.join(map(str, paths))}")

    if MOBILITY in args.questions or not args.questions:
        if not args.mobility.exists():
            print(f"skip {MOBILITY}: {args.mobility} not found")
            return
        fig, table, size = plot_mobility(args.mobility, args.mobility_top,
                                          args.mobility_others, args.mobility_sideways,
                                          args.mobility_annotate)
        kind = "butterfly" if args.mobility_sideways else "vbar"
        stem = args.out_dir / "SD" / f"{MOBILITY}_mobility_{kind}"
        paths = plots.save(fig, stem, args.ext)
        if not args.no_csv:   # all countries, short names
            table.to_csv(args.table_dir / f"{stem.name}_table.csv", index=False)
        print(f"{MOBILITY}: {size} -> {', '.join(map(str, paths))}")


if __name__ == "__main__":
    main()
