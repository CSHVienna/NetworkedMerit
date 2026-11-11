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
