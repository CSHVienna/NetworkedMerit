"""Validation of the inferred demographics against the self-reports.

Works on the aggregated outputs of batch_compare_reported_vs_inferred_demographics.py
(per question and sample: ``*_metrics.csv`` and ``*_confusion.csv``) and on
the labels of the hand-checked name matches (annotate_name_matches.py):

1. is the link right? share of correct links (`verification_table`);
2. does the inference agree with the self-report? accuracy, Cohen's kappa,
   baseline, F1 (`agreement_table`), and in the shares of each category
   (`share_table`, `tvd_table`).
"""

from pathlib import Path

import numpy as np
import pandas as pd

from libs.survey.questions import QUESTIONS as SURVEY_QUESTIONS
from libs.utils.constants import RESIDUALS
from libs.utils.stats import cohen_kappa, wilson_ci

# Compared questions: id -> display name.
QUESTIONS = {"SD1": "Gender", "SD4": "Country", "SD7": "Ethnicity"}
# Samples: every matched respondent ("all"), or only those whose name matches
# one invited author ("unique", quoted in the paper); file-name suffix of each.
SAMPLES = {"all": "", "unique": "_unique"}
SAMPLE_LABELS = {"all": "All matched", "unique": "One candidate email"}
MAIN_SAMPLE = "unique"
AVERAGE_ROWS = ["macro avg", "weighted avg", "accuracy"]


def table_stem(tables_dir: str | Path, question: str, sample: str) -> Path:
    """``<tables_dir>/<id>_<name>_vs_metadata[_unique]`` of the comparison script."""
    return Path(tables_dir) / f"{question}_{SURVEY_QUESTIONS[question].name}_vs_metadata{SAMPLES[sample]}"


def load_comparison_tables(tables_dir: str | Path) -> tuple[dict, dict, list[str]]:
    """Metrics and confusion tables keyed by (question, sample), and the samples
    complete for every question (a missing table is reported)."""
    metrics, confusion = {}, {}
    for q in QUESTIONS:
        for s, suffix in SAMPLES.items():
            stem = table_stem(tables_dir, q, s)
            try:
                metrics[(q, s)] = pd.read_csv(f"{stem}_metrics.csv").set_index("class")
                confusion[(q, s)] = pd.read_csv(f"{stem}_confusion.csv", index_col="reported")
            except FileNotFoundError:
                print(f"missing: {stem.name}_metrics/_confusion.csv "
                      f"(run the comparison for {q}{' with --unique-candidates' if suffix else ''})")
    samples = [s for s in SAMPLES if all((q, s) in confusion for q in QUESTIONS)]
    return metrics, confusion, samples


def load_annotation(path: str | Path) -> pd.DataFrame:
    """Labels of the hand-checked links (no names or emails), with ``several``
    flagging responses with more than one candidate."""
    ann = pd.read_csv(path, dtype=str,
                      usecols=["n_candidates", "label", "matched_candidates", "saw_demographics"])
    ann["several"] = ann["n_candidates"].astype(int) > 1
    return ann


def comparable(confusion: pd.DataFrame) -> pd.DataFrame:
    """Confusion counts of the substantive categories (as used for the metrics)."""
    return confusion.loc[[r for r in confusion.index if r not in RESIDUALS],
                         [k for k in confusion.columns if k not in RESIDUALS]]


def _diagonal(c: pd.DataFrame) -> int:
    return int(sum(c.at[x, x] for x in c.index if x in c.columns))


# ---------------------------------------------------------------------------
# 1. Is the link right?
# ---------------------------------------------------------------------------
def _verification_row(a: pd.DataFrame, group: str) -> dict:
    k = (a["label"] == "correct").sum()
    n = k + (a["label"] == "incorrect").sum()
    lo, hi = wilson_ci(k, n)
    return {"candidate emails": group, "checked": len(a), "correct": k,
            "incorrect": n - k, "unsure": (a["label"] == "unsure").sum(),
            "share correct": k / n if n else np.nan, "CI low": lo, "CI high": hi}


def verification_table(ann: pd.DataFrame) -> pd.DataFrame:
    """Share of correct links (Wilson 95% CI; "unsure" left out), for all
    checked responses and by one / several candidate emails."""
    return pd.DataFrame([_verification_row(ann, "any"),
                         _verification_row(ann[~ann["several"]], "one"),
                         _verification_row(ann[ann["several"]], "several")])


# ---------------------------------------------------------------------------
# 2. Does the inference agree with the self-report?
# ---------------------------------------------------------------------------
def agreement_table(metrics: dict, confusion: dict, samples: list[str]) -> pd.DataFrame:
    """Per question and sample: n, accuracy (Wilson CI), baseline (always the
    most common reported category), Cohen's kappa, macro and weighted F1."""
    rows = []
    for q in QUESTIONS:
        for s in samples:
            c = comparable(confusion[(q, s)])
            n = int(c.to_numpy().sum())
            k = _diagonal(c)
            lo, hi = wilson_ci(k, n)
            m = metrics[(q, s)]
            rows.append({"question": q, "attribute": QUESTIONS[q], "sample": s, "n": n,
                         "accuracy": k / n, "CI low": lo, "CI high": hi,
                         "baseline": c.sum(axis=1).max() / n, "kappa": cohen_kappa(c),
                         "macro F1": m.at["macro avg", "f1"],
                         "weighted F1": m.at["weighted avg", "f1"]})
    return pd.DataFrame(rows)


def country_precision_recall(metrics: pd.DataFrame, min_n: int = 20) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-country metrics of SD4: countries with at least ``min_n`` respondents
    (by support), and the smaller ones."""
    pc = metrics.drop(index=AVERAGE_ROWS)
    return pc[pc["support"] >= min_n].sort_values("support"), pc[pc["support"] < min_n]


def share_table(confusion: pd.DataFrame, top: int | None = None) -> pd.DataFrame:
    """Reported and inferred share of each category (substantive pairs), their
    difference (pp) and ratio. With ``top``, the ``top`` largest reported
    categories are kept and the rest summed into "Others"."""
    c = comparable(confusion)
    n = c.to_numpy().sum()
    t = pd.DataFrame({"reported": c.sum(axis=1) / n, "inferred": c.sum(axis=0) / n}).fillna(0)
    if top:
        keep = t["reported"].nlargest(top).index
        t = pd.concat([t.loc[keep], t.drop(index=keep).sum().to_frame("Others").T])
    else:
        t = t.sort_values("reported", ascending=False)
    t["difference (pp)"] = 100 * (t["inferred"] - t["reported"])
    t["inferred / reported"] = t["inferred"] / t["reported"]
    return t


def total_variation(confusion: pd.DataFrame) -> float:
    """Total variation distance between the reported and the inferred shares."""
    c = comparable(confusion)
    n = c.to_numpy().sum()
    return 0.5 * (c.sum(axis=1) / n).sub(c.sum(axis=0) / n, fill_value=0).abs().sum()


def tvd_table(confusion: dict, samples: list[str]) -> pd.DataFrame:
    """Total variation distance per question and sample."""
    return pd.DataFrame([{"question": q, "attribute": QUESTIONS[q], "sample": s,
                          "TVD": total_variation(confusion[(q, s)])}
                         for q in QUESTIONS for s in samples])


# ---------------------------------------------------------------------------
# Text for the paper
# ---------------------------------------------------------------------------
def _agreement_text(summary: pd.DataFrame, question: str, sample: str) -> str:
    """"93.1% (95% CI ...; κ = 0.86; n = 1,234)" of one question."""
    r = summary.set_index(["question", "sample"]).loc[(question, sample)]
    return (f"{r['accuracy']:.1%} (95% CI {r['CI low']:.1%}–{r['CI high']:.1%}; "
            f"κ = {r['kappa']:.2f}; n = {int(r['n']):,})")


def _share_gap_text(share_tables: dict, question: str, category: str) -> str:
    """"12.3% reported vs 10.1% inferred" of one category."""
    r = share_tables[question].loc[category]
    return f"{100 * r['reported']:.1f}% reported vs {100 * r['inferred']:.1f}% inferred"


def paper_paragraph(verification: pd.DataFrame, summary: pd.DataFrame, tvds: pd.DataFrame,
                    metrics: dict, share_tables: dict, sample: str = MAIN_SAMPLE) -> str:
    """The validation paragraph of the paper, filled in from `verification_table`,
    `agreement_table`, `tvd_table`, the comparison metrics and the `share_table`s."""
    a = verification.set_index("candidate emails").loc["any"]
    tvd = tvds.set_index(["question", "sample"])["TVD"]
    recall7 = metrics[("SD7", sample)]["recall"]
    acc = lambda q: _agreement_text(summary, q, sample)              # noqa: E731
    gap = lambda q, cat: _share_gap_text(share_tables, q, cat)       # noqa: E731
    return f'''
To validate the demographics inferred for the targeted authors, we linked respondents
to their record in the invitation list by the full name they gave in the survey
(exact match after normalization) and compared the inferred attributes with their
self-reports. A random sample of {int(a["checked"])} links checked by hand contained
{int(a["correct"])} correct, {int(a["incorrect"])} incorrect and {int(a["unsure"])}
undecidable links (share correct {a["share correct"]:.1%}, 95% CI
{a["CI low"]:.1%}–{a["CI high"]:.1%}). We report results for respondents whose name
matched a single invited author.

Inferred gender agreed with self-reported gender for {acc("SD1")}, and the country of
affiliation with the self-reported country of residence for {acc("SD4")}. Inferred
race agreed with self-reported ethnicity for {acc("SD7")}: recall was high for
White/Caucasian respondents ({recall7["White/Caucasian"]:.0%}) and lower for
Hispanic/Latino ({recall7["Hispanic/Latino"]:.0%}), Asian ({recall7["Asian"]:.0%}) and
Black respondents ({recall7["Black"]:.0%}).

At the aggregate level, on which the comparison between respondents and targeted
authors relies, the inferred distributions were close to the self-reported ones for
gender (total variation distance {tvd.loc[("SD1", sample)]:.3f}; women:
{gap("SD1", "Female")}) and country (TVD {tvd.loc[("SD4", sample)]:.3f}). For
ethnicity (TVD {tvd.loc[("SD7", sample)]:.3f}) the inference under-counted Asian
({gap("SD7", "Asian")}) and Black ({gap("SD7", "Black")}) respondents and over-counted
Hispanic/Latino ones ({gap("SD7", "Hispanic/Latino")}); comparisons by ethnicity
between respondents and targeted authors should be read with this in mind.
'''
