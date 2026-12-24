"""Aggregated survey descriptives and the targeted-population distributions.

Two aggregated inputs (no individual responses are needed):

* **SI frequencies** (`SI_FREQUENCIES`): one row per (question item, answer)
  with columns ``variable, column, value, n, pct``. ``variable`` starts with
  the question id, followed by ``": <item>"`` for matrix questions
  (``"SA1: Being lucky"``) or a free description (``"SD2 Birth year"``).
  Multi-select questions are flagged ``"(multi-select)"`` and have one row
  per option, ``n`` being the number of respondents who ticked it.
  ``value == "No answer"`` counts respondents with no recorded answer;
  ``"-99"`` is the Qualtrics code for an item that was seen but skipped.
* **Targeted distributions** (`TARGETED_CACHE`): value counts of
  ``inferred_gender``, ``country`` and ``inferred_race`` over every targeted
  corresponding author, built from the email-metadata tarball by
  `build_targeted_cache` (`code/scripts_py/build_targeted_cache.py`, run once before run_all.sh).

Survey answers and targeted values live in different category spaces;
`harmonize_targeted` maps targeted values onto the survey labels
(``mostly_male`` -> ``Male``, ``api`` -> ``Asian``) and `short_country_names`
gives both sides the same short country names (`libs.country.short_name`).
"""

from __future__ import annotations

import json
import re
import tarfile
from pathlib import Path

import numpy as np
import pandas as pd

from libs.country import short_name
from libs.survey.questions import Question, skipped_label_default
from libs.utils.constants import (GENDER_MAP, OTHERS, RACE_MAP, RESIDUALS, SKIPPED_CODE,
                                  UNANSWERED)
from libs.utils.paths import LABELS_DIR, SI_FREQUENCIES, TARGETED_CACHE, TARGETED_METADATA
from libs.utils.stats import divergence

# Five-point impact scale (SA1, SA3), negative -> positive.
LIKERT_IMPACT = (
    "Very negative impact", "Somewhat negative impact", "Neutral impact",
    "Somewhat positive impact", "Very positive impact",
)
TARGET_ATTRIBUTES = ("inferred_gender", "country", "inferred_race")

# ---------------------------------------------------------------------------
# SI frequencies
# ---------------------------------------------------------------------------
def _read_si_table(path: str | Path) -> pd.DataFrame:
    """One SI table in the ``variable, column, value, n`` layout.

    Also accepts the per-code counts layout ``question, code, label, n, N``
    (e.g. ``SI_counts_SD1_SD4_SD7_hiring_sample.csv``): ``code == -99`` becomes
    the value ``"-99"`` (relabelled per question later), other codes keep
    their label, zero-count rows are dropped and ``N`` (the sample size) is kept.
    """
    df = pd.read_csv(path, dtype={"value": str, "code": str, "value_code": str})
    if "value_code" in df:
        return _read_coded_table(df)
    if "variable" in df and "column" not in df:
        return _read_coded_table(_from_slugs(df))
    if "variable" in df:
        return df
    code = df["code"].str.strip()
    df = df.assign(variable=df["question"], column=df["question"],
                   value=df["label"].where(code != SKIPPED_CODE, SKIPPED_CODE))
    return df.loc[df["n"] > 0, ["variable", "column", "value", "n", "N"]]


def _read_coded_table(df: pd.DataFrame,
                      labels_dir: str | Path = LABELS_DIR) -> pd.DataFrame:
    """The raw-codes layout ``variable, qualtrics_column, value_code, n, N``
    (e.g. ``SI_counts_SD2_SD3_SD8_SA1_SA3_analytic_sample.csv``).

    Codes become labels via ``<labels_dir>/<question>.json`` (unlisted codes
    and ``"-99"`` are kept as is), ``"No answer ..."`` becomes `UNANSWERED`,
    and matrix rows ``"SA1 SA1_1: <item>"`` become ``"SA1: <item>"``, the item
    taken from ``<question>_items.json`` (keyed by Qualtrics column) when
    present, as the exported item texts are truncated.
    """
    question = df["variable"].str.extract(r"^([A-Z]+\d+)", expand=False)
    item = df["variable"].str.extract(r"^[A-Z]+\d+ [A-Z]+\d+_\d+:\s*(.+)$", expand=False)
    code = df["value_code"].str.strip()
    value = code.where(~code.str.startswith("No answer"), UNANSWERED)
    for q in question.dropna().unique():
        rows = question == q
        labels = Path(labels_dir) / f"{q}.json"
        if labels.is_file():
            mapping = {k: v for k, v in json.loads(labels.read_text()).items()
                       if k != SKIPPED_CODE}
            value[rows] = value[rows].replace(mapping)
        items = Path(labels_dir) / f"{q}_items.json"
        if items.is_file():
            full = df.loc[rows, "qualtrics_column"].map(json.loads(items.read_text()))
            item[rows] = full.fillna(item[rows])
    variable = df["variable"].where(item.isna(), question + ": " + item)
    df = df.assign(variable=variable, column=df["qualtrics_column"], value=value)
    return df.loc[df["n"] > 0, ["variable", "column", "value", "n", "N"]]


def _from_slugs(df: pd.DataFrame,
                labels_dir: str | Path = LABELS_DIR) -> pd.DataFrame:
    """The slug layout ``variable, value, n, pct_of_N, N`` (e.g.
    ``SI_counts_descriptives_N5883.csv``) recast to the raw-codes layout of
    `_read_coded_table`.

    ``variable`` is the snake-cased question text: ``"sd1_to_which_..."``,
    ``"sa1_10_..._being_able_to_network_strategically"`` (matrix item, matched
    to ``<question>_items.json`` by its text) or ``"sd7_1_..._asian"``
    (multi-select option 1, rows ``value == "1"`` counting who ticked it; its
    ``"-99"`` row, the same for every option, is kept once).
    """
    slug = df["variable"]
    question = slug.str.extract(r"^([a-z]+\d+)", expand=False).str.upper()
    option = slug.str.extract(r"^[a-z]+\d+_(\d+)_", expand=False)
    variable, column = question.copy(), slug.copy()
    value = df["value"].astype(str).str.strip()
    keep = pd.Series(True, index=df.index)
    for q in question.dropna().unique():
        rows = (question == q) & option.notna()
        if not rows.any():
            continue
        items = Path(labels_dir) / f"{q}_items.json"
        if items.is_file():   # matrix: item text -> its Qualtrics column
            norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())  # noqa: E731
            by_text = {norm(t): c for c, t in json.loads(items.read_text()).items()}
            for i in slug[rows].index:
                col = next((c for t, c in by_text.items() if norm(slug[i]).endswith(t)),
                           f"{q}_{option[i]}")
                variable[i], column[i] = f"{q} {q}_{option[i]}: {slug[i]}", col
        else:                 # multi-select: one 0/1 column per option
            variable[rows] = f"{q} (multi-select)"
            ticked = rows & (value == "1")
            other = rows & ~value.isin(["0", "1"])   # "-99", "No answer": same per option
            keep &= ~rows | ticked | other
            keep[value[other].duplicated().loc[lambda d: d].index] = False
            value[ticked] = option[ticked]
    return pd.DataFrame({"variable": variable, "qualtrics_column": column,
                         "value_code": value, "n": df["n"], "N": df["N"]})[keep]


def load_frequencies(*paths: str | Path) -> pd.DataFrame:
    """Read SI frequency tables and parse their ``variable`` column.

    With several tables, a question in a later table replaces it in the
    earlier ones (each question comes from exactly one sample). Adds
    ``question`` (e.g. ``"SA1"``), ``item`` (the matrix row, or the question
    id for single-item questions) and ``multi_select`` (bool).
    """
    tables = []
    for path in paths or (SI_FREQUENCIES,):
        df = _read_si_table(path)
        df = df.join(df["variable"].str.extract(
            r"^(?P<question>[A-Z]+\d+)(?::\s*(?P<item>.+))?"))
        tables = [t[~t["question"].isin(df["question"])] for t in tables] + [df]
    df = pd.concat(tables, ignore_index=True)
    df["item"] = df["item"].fillna(df["question"])
    df["multi_select"] = df["variable"].str.contains("multi-select", case=False, regex=False)
    return df


def available_questions(freq: pd.DataFrame) -> list[str]:
    """Question ids present in the SI table, in file order."""
    return list(dict.fromkeys(freq["question"].dropna()))


def is_multi_select(freq: pd.DataFrame, question: str) -> bool:
    return bool(freq.loc[freq["question"] == question, "multi_select"].any())


def n_respondents(freq: pd.DataFrame, question: str | None = None) -> int:
    """Sample size: the table's ``N`` for ``question`` when given, else the
    most common total over the single-choice variables."""
    if question is not None and "N" in freq:
        n = freq.loc[freq["question"] == question, "N"].dropna()
        if len(n):
            return int(n.iloc[0])
    totals = freq[~freq["multi_select"]].groupby("variable")["n"].sum()
    return int(totals.mode().iloc[0])


def question_counts(freq: pd.DataFrame, question: str, *,
                    code_labels: dict[str, str] | None = None,
                    keep_unanswered: bool = False) -> pd.DataFrame:
    """Answer counts of one question as an items x answers table.

    Single-item and multi-select questions give a one-row table. The
    ``"No answer"`` rows are dropped unless ``keep_unanswered`` (so shares are
    over respondents who answered); ``code_labels`` relabels raw codes, e.g.
    ``{"-99": "Do not know"}``. Answers sharing a label after relabelling are
    summed.
    """
    rows = freq[freq["question"] == question]
    if rows.empty:
        raise KeyError(f"{question} is not in the SI frequencies")
    if not keep_unanswered:
        rows = rows[rows["value"] != UNANSWERED]
    rows = rows.assign(value=rows["value"].replace(code_labels or {}))
    return rows.pivot_table(index="item", columns="value", values="n",
                            aggfunc="sum", fill_value=0, sort=False)


def check_multi_select(counts: pd.Series, base: int) -> None:
    """Fail on multi-select counts that equal the sample size for every option.

    That pattern means the table counted non-missing values of each 0/1
    option column instead of the respondents who ticked it.
    """
    if len(counts) and (counts >= base).all():
        raise ValueError(
            f"every option has n = {base} (the whole sample); the SI "
            "table seems to count non-missing values per option column rather "
            "than ticked options. Re-export it counting the 1s.")


def label_order(question: str, labels_dir: str | Path = LABELS_DIR) -> list[str]:
    """Answer labels in questionnaire order, from ``<labels_dir>/<question>.json``."""
    with open(Path(labels_dir) / f"{question}.json") as f:
        return list(dict.fromkeys(json.load(f).values()))


def skipped_label(question: str, labels_dir: str | Path = LABELS_DIR,
                  default: str | None = None) -> str:
    """Label of the ``-99`` code for a question: from its labels file, else
    ``default`` (by default "Do not know" for SA, "No answer" for SD questions)."""
    default = default or skipped_label_default(question)
    path = Path(labels_dir) / f"{question}.json"
    if path.is_file():
        with open(path) as f:
            return json.load(f).get(SKIPPED_CODE, default)
    return default


# ---------------------------------------------------------------------------
# Ordering, shares and long-tail grouping
# ---------------------------------------------------------------------------
def _is_residual(labels, residuals=RESIDUALS) -> np.ndarray:
    return np.array([str(c) in residuals for c in labels], dtype=bool)


def order_answers(counts: pd.Series | pd.DataFrame, order=None, *,
                  residuals=RESIDUALS):
    """Reorder the answer categories in the index (transpose to order columns).

    ``order`` is a sequence of labels (matched case-insensitively and renamed
    to that spelling; unlisted answers follow in their current order),
    ``"numeric"``, ``"frequency"`` (descending row total) or None (keep).
    Residual answers always go last.
    """
    if order not in (None, "numeric", "frequency"):
        canonical = {str(o).lower(): o for o in order}
        counts = counts.groupby(
            [canonical.get(str(c).lower(), c) for c in counts.index], sort=False).sum()
        rank = {o: i for i, o in enumerate(order)}
        key = [rank.get(c, len(rank)) for c in counts.index]
    elif order == "numeric":
        key = pd.to_numeric(pd.Series(counts.index), errors="coerce").fillna(np.inf)
    elif order == "frequency":
        totals = counts if counts.ndim == 1 else counts.sum(axis=1)
        key = -totals.to_numpy(dtype=float)
    else:
        key = np.zeros(len(counts))
    residual = _is_residual(counts.index, residuals)
    positions = sorted(range(len(counts)), key=lambda i: (residual[i], key[i], i))
    return counts.iloc[positions]


def shares(counts: pd.Series, base: float | None = None) -> pd.Series:
    """Percentages of ``base`` (default: the total of ``counts``)."""
    return counts / (counts.sum() if base is None else base) * 100


def collapse_tail(pct: pd.DataFrame, coverage: float, *,
                  residuals=RESIDUALS) -> pd.DataFrame:
    """Merge the long tail of categories (rows) into ``"Others"``.

    For each column the largest non-residual rows are kept until they cover
    ``coverage`` (0-1) of it; rows kept by no column are summed into
    ``"Others"``, placed before the residual rows. Row order is otherwise kept.
    """
    residual = _is_residual(pct.index, residuals)
    main = pct[~residual]
    keep = set()
    for col in pct.columns:
        ranked = main[col].sort_values(ascending=False)
        covered = ranked.cumsum().shift(fill_value=0) < coverage * 100
        covered.iloc[:1] = True              # always keep the top category
        keep |= set(ranked.index[covered])
    tail = [c for c in main.index if c not in keep]
    if not tail:
        return pct
    others = pct.loc[tail].sum().to_frame(OTHERS).T
    return pd.concat([main.drop(tail), others, pct[residual]])


# ---------------------------------------------------------------------------
# Targeted population
# ---------------------------------------------------------------------------
def build_targeted_cache(tar_path: str | Path = TARGETED_METADATA,
                         out: str | Path = TARGETED_CACHE,
                         attributes=TARGET_ATTRIBUTES,
                         chunksize: int = 1_000_000) -> pd.DataFrame:
    """Count every value of ``attributes`` over the full email metadata.

    Streams the CSV inside ``tar_path`` in chunks and writes a long table
    ``attr, value, counts`` (missing values included) to ``out``.
    """
    totals = {a: pd.Series(dtype=float) for a in attributes}
    with tarfile.open(tar_path) as tar:
        member = next(m for m in tar.getnames() if m.endswith(".csv"))
        for chunk in pd.read_csv(tar.extractfile(member), dtype=str,
                                 usecols=list(attributes), chunksize=chunksize):
            for a in attributes:
                totals[a] = totals[a].add(chunk[a].value_counts(dropna=False),
                                          fill_value=0)
    table = pd.DataFrame(
        [{"attr": a, "value": v, "counts": int(n)}
         for a in attributes for v, n in totals[a].items()])
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out, index=False)
    return table


def load_targeted(attribute: str, path: str | Path = TARGETED_CACHE) -> pd.Series:
    """Raw value counts of one targeted attribute (see `build_targeted_cache`)."""
    table = pd.read_csv(path)
    rows = table[table["attr"] == attribute]
    if rows.empty:
        raise KeyError(f"{attribute} is not in {path}")
    return rows.set_index("value")["counts"]


def _targeted_country(value) -> str:
    if pd.isna(value) or str(value).strip() in ("", "N/A"):
        return "Unknown"
    return "Multiple" if value == "Multiple" else short_name(str(value))


def harmonize_targeted(counts: pd.Series, attribute: str) -> pd.Series:
    """Map raw targeted values onto survey labels and sum (unmapped dropped)."""
    if attribute == "country":
        keys = counts.index.map(_targeted_country)
    else:
        keys = counts.index.map({"inferred_gender": GENDER_MAP,
                                 "inferred_race": RACE_MAP}[attribute])
    return counts.groupby(keys).sum()


def targeted_counts(attribute: str, path: str | Path = TARGETED_CACHE) -> pd.Series:
    """Counts of one targeted attribute in survey categories (`load_targeted`,
    then `harmonize_targeted`)."""
    return harmonize_targeted(load_targeted(attribute, path), attribute)


def respondent_answers(freq: pd.DataFrame, question: str) -> tuple[pd.Series | None, str]:
    """(counts per answer, unanswered included; "") of one question, or
    (None, why not) when the SI table has no usable version of it: the
    question is missing, or its multi-select counts fail `check_multi_select`."""
    if question not in available_questions(freq):
        return None, f"{question}: not in the SI table yet"
    counts = question_counts(freq, question, keep_unanswered=True).iloc[0]
    if is_multi_select(freq, question):
        try:
            check_multi_select(counts, n_respondents(freq))
        except ValueError as err:
            return None, f"{question}: {err}"
    return counts, ""


def short_country_names(counts: pd.Series, residuals=RESIDUALS) -> pd.Series:
    """Relabel country answers with their short names (`libs.country.short_name`,
    e.g. "United States of America" -> "United States") and sum duplicates."""
    keys = [c if c in residuals else short_name(str(c)) for c in counts.index]
    return counts.groupby(keys, sort=False).sum()


# ---------------------------------------------------------------------------
# Shares plotted in the SI figures (plot_survey_descriptives.py)
# ---------------------------------------------------------------------------
def answer_order(question: str, spec: Question):
    """Order of the answers of a question (see `Question.order`)."""
    if spec.order == "labels":
        return label_order(question)
    if spec.order == "likert":
        return LIKERT_IMPACT
    return spec.order


def answer_counts(freq: pd.DataFrame, question: str, keep_unanswered: bool = False) -> pd.DataFrame:
    """Items x answers counts, with "-99" relabelled (`skipped_label`)."""
    return question_counts(freq, question, code_labels={SKIPPED_CODE: skipped_label(question)},
                           keep_unanswered=keep_unanswered)


def single_item_answers(freq: pd.DataFrame, question: str, spec: Question,
                        keep_unanswered: bool = False) -> tuple[pd.Series, int, bool]:
    """Counts of a single-item question, their denominator and the multi-select flag.

    Multi-select shares are over all respondents (they may add up to >100%).
    """
    counts = answer_counts(freq, question, keep_unanswered).iloc[0]
    if spec.countries:
        counts = short_country_names(counts)
    multi = is_multi_select(freq, question)
    base = n_respondents(freq, question) if multi else int(counts.sum())
    if multi:
        check_multi_select(counts, base)
    return counts, base, multi


def item_shares(freq: pd.DataFrame, question: str, spec: Question,
                keep_unanswered: bool = False) -> tuple[pd.DataFrame, str]:
    """% of each answer per item (rows: items), and the sample size as text."""
    counts = order_answers(answer_counts(freq, question, keep_unanswered).T,
                           answer_order(question, spec)).T
    pct = counts.div(counts.sum(axis=1), axis=0) * 100
    return pct, f"n = {int(counts.sum(axis=1).max())} per item (max)"


def answer_shares(freq: pd.DataFrame, question: str, spec: Question,
                  keep_unanswered: bool = False) -> tuple[pd.Series, str]:
    """% of each answer of a single-item question (long tail collapsed), and n."""
    counts, base, _ = single_item_answers(freq, question, spec, keep_unanswered)
    pct = shares(order_answers(counts, answer_order(question, spec)), base)
    if spec.top_coverage:
        pct = collapse_tail(pct.to_frame("pct"), spec.top_coverage)["pct"]
    return pct, f"n = {base}"


def respondents_vs_targeted(freq: pd.DataFrame, question: str, spec: Question,
                            keep_unanswered: bool = False,
                            targeted_cache: str | Path = TARGETED_CACHE
                            ) -> tuple[pd.DataFrame, str, str]:
    """% per answer of respondents and of targeted authors (one column each),
    the divergence between them as text, and the sizes as text."""
    respondents, base, multi = single_item_answers(freq, question, spec, keep_unanswered)
    targeted = targeted_counts(spec.target, targeted_cache)
    n_targeted = int(targeted.sum())
    groups = {f"Respondents (N={base:,})": shares(respondents, base),
              f"Targeted authors (N={n_targeted:,})": shares(targeted)}
    pct = order_answers(pd.DataFrame(groups).fillna(0), answer_order(question, spec))
    if spec.top_coverage:
        pct = collapse_tail(pct, spec.top_coverage)

    # multi-select shares are not a distribution: the divergence compares selections
    jsd, tvd = divergence(*(pct[c] for c in pct.columns))
    note = f"Jensen–Shannon divergence {jsd:.3f} bits · total variation {tvd:.3f}"
    if multi:
        note += " (over selections)"
    return pct, note, f"{base:,} respondents vs {n_targeted:,} targeted"


def load_mobility(path: str | Path) -> pd.DataFrame:
    """Per-country mobility table (born_n, resident_n, left_country_of_birth,
    arrived_from_abroad, net) under short country names, variants merged."""
    mob = pd.read_csv(path)
    mob["country"] = mob["country"].map(short_name)
    return mob.groupby("country", as_index=False, sort=False).sum()


# ---------------------------------------------------------------------------
# Numbers quoted in the paper (code/notebooks/3_respondents_descriptives.ipynb)
# ---------------------------------------------------------------------------
def age_counts(birth_years: pd.Series, survey_year: int) -> pd.Series:
    """Respondents per age (index sorted), from counts per birth year; non-year
    answers ("-99", ...) are dropped."""
    years = birth_years[birth_years.index.astype(str).str.fullmatch(r"\d{4}")]
    return pd.Series(years.to_numpy(), index=survey_year - years.index.astype(int)).sort_index()


def impact_shares(freq: pd.DataFrame, question: str) -> pd.DataFrame:
    """Per item, % of all respondents answering positive / neutral / negative
    (very + somewhat), "do not know" and "no answer", plus n."""
    c = question_counts(freq, question, code_labels={SKIPPED_CODE: "Do not know"},
                        keep_unanswered=True)
    c = order_answers(c.T, LIKERT_IMPACT).T   # standard labels ("Neutral Impact" -> "Neutral impact")
    base = c.sum(axis=1)
    table = pd.DataFrame({
        "positive": c.filter(like="positive").sum(axis=1),
        "neutral": c["Neutral impact"],
        "negative": c.filter(like="negative").sum(axis=1),
        "do not know": c.get("Do not know", 0),
        "no answer": c.get(UNANSWERED, 0),
    }).div(base, axis=0).mul(100).round(1)
    return table.assign(n=base)
