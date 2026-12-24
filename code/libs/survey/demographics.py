"""Self-reported survey demographics vs the inferred email metadata.

Compares SD1 (gender), SD4 (country of residence) and SD7 (ethnicity) from the
Qualtrics export with the corresponding-authors email metadata
(`inferred_gender`, `country`, `inferred_race`).

Linking: the survey has no email field, so responses are linked by name only.
The full name each respondent typed (ND1, `SURVEY_NAME_COL`) is normalized
(ASCII, lowercase, letters only) and must equal the normalized `fullname` of an
invited author -- an exact match, no fuzzy matching. The match file holds one
row per (response, candidate) with ``survey_*`` (self-reported) and ``em_*``
(email metadata) columns; a response with several candidates keeps an
attribute only if all candidates agree on it.
"""

import json
import os
import re
import tarfile
import unicodedata
import zipfile
from pathlib import Path

import pandas as pd

from libs.survey.questions import QUALTRICS_COLUMNS, QUESTIONS
from libs.utils.constants import GENDER_MAP, RACE_MAP, RESIDUALS
from libs.utils.paths import LABELS_DIR, NAME_MATCH_FILE, TARGETED_METADATA
from libs.utils.stats import classification_metrics, wilson_ci

COMPARED = {"SD1": "gender", "SD4": "country", "SD7": "ethnicity"}   # question -> attribute

# ND1 "Full name (first name, last name)", typed by the respondent.
SURVEY_NAME_COL = "QID1214053778_1_TEXT"
NO_ANSWER = {"-99", "-98", ""}
# Other self-reported answers kept in the match file as identity evidence
# (match-file column -> export column).
SURVEY_EVIDENCE = {
    "survey_institution": "QID1214053771_TEXT",       # AC7
    "survey_orcid": "QID1214053778_3_TEXT",           # ND1 profile links
    "survey_google_scholar": "QID1214053778_2_TEXT",
    "survey_researchgate": "QID1214053778_6_TEXT",
    "survey_web_of_science": "QID1214053778_7_TEXT",
    "survey_scopus": "QID1214053778_8_TEXT",
}
# Answers kept as text: match-file column -> (label file, export column).
SURVEY_ANSWERS = {f"survey_{QUESTIONS[q].name}": (q, QUALTRICS_COLUMNS[q]) for q in COMPARED}
SURVEY_ANSWERS["survey_country_birth"] = ("SD3", QUALTRICS_COLUMNS["SD3"])
# AC9 main research area and its "Other" free text, kept as survey_field.
FIELD_COL = QUALTRICS_COLUMNS["AC9"]
FIELD_OTHER_COL = "QID1214053769_30_TEXT"
# Consent: respondents must check both boxes ("1,2").
CONSENT_COL, CONSENT_VALUE = "QID3554", "1,2"

# Email-metadata columns kept in the match file (prefixed "em_").
EM_COLS = ["email", "fullname", "given_name", "family_name", "firstname",
           "lastname", "country", "countries", "organizations", "topics",
           "pubyears", "inferred_gender", "inferred_race",
           "inferred_ethnicity_fullname"]

# Country name variants -> canonical name (applied to both sources).
COUNTRY_ALIASES = {
    "united states of america": "United States", "united states": "United States",
    "czechia (czech republic)": "Czechia", "czech republic": "Czechia",
    "russian federation": "Russia",
    "republic of korea": "South Korea", "korea, republic of": "South Korea",
    "korea (south)": "South Korea",
    "iran (islamic republic of)": "Iran", "iran, islamic republic of": "Iran",
    "turkiye": "Turkey", "türkiye": "Turkey",
    "viet nam": "Vietnam",
    "taiwan, province of china": "Taiwan",
    "hong kong (s.a.r.)": "Hong Kong", "hong kong s.a.r.": "Hong Kong",
    "bolivia (plurinational state of)": "Bolivia",
    "venezuela (bolivarian republic of)": "Venezuela",
    "venezuela, bolivarian republic of...": "Venezuela",
    "tanzania, united republic of...": "Tanzania", "united republic of tanzania": "Tanzania",
    "moldova, republic of...": "Moldova", "republic of moldova": "Moldova",
    "syrian arab republic": "Syria",
    "lao people's democratic republic": "Laos",
    "brunei darussalam": "Brunei",
    "cote d'ivoire": "Ivory Coast", "côte d'ivoire": "Ivory Coast",
    "the former yugoslav republic of macedonia": "North Macedonia",
    "macedonia": "North Macedonia",
    "palestine state": "Palestine", "state of palestine": "Palestine",
    "eswatini (fmr. \"swaziland\")": "Eswatini", "swaziland": "Eswatini",
}


# ---------------------------------------------------------------------------
# Qualtrics export
# ---------------------------------------------------------------------------
def read_labels(question: str, labels_dir: str | Path = LABELS_DIR) -> dict[str, str]:
    """Answer code -> label of a question (``<labels_dir>/<question>.json``)."""
    with open(Path(labels_dir) / f"{question}.json") as f:
        return json.load(f)


def read_export(path: str | Path) -> tuple[pd.DataFrame, dict]:
    """(responses, {column: question text}) from a Qualtrics CSV export (.csv
    or a .zip holding one CSV), with question IDs as column names."""
    path = str(path)
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".csv")]
            if len(names) != 1:
                raise ValueError(f"Expected exactly one CSV in {path}, found {names}")
            with z.open(names[0]) as f:
                df = pd.read_csv(f, header=[0, 1], dtype=str, low_memory=False)
    else:
        df = pd.read_csv(path, header=[0, 1], dtype=str, low_memory=False)
    question_texts = dict(df.columns)
    df.columns = df.columns.get_level_values(0)
    return df, question_texts


def filters_label(finished: int, max_start_date: str, min_start_date: str | None = None,
                  require_consent: bool = True) -> str:
    """The response filters as text (also stored in the match file)."""
    return (f"finished == {finished}, startDate < {max_start_date}"
            + (f", startDate >= {min_start_date}" if min_start_date else "")
            + (", consent given" if require_consent else ""))


def filter_responses(df: pd.DataFrame, finished: int, max_start_date: str,
                     min_start_date: str | None = None, require_consent: bool = True) -> pd.DataFrame:
    """Responses (un)finished, started in the date window, with consent."""
    n0 = len(df)
    df = df[df["finished"] == str(finished)]
    start = pd.to_datetime(df["startDate"], errors="coerce")
    df = df[start < pd.Timestamp(max_start_date)]
    if min_start_date:
        df = df[start >= pd.Timestamp(min_start_date)]
    if require_consent and CONSENT_COL in df.columns:
        df = df[df[CONSENT_COL] == CONSENT_VALUE]
    print(f"Filtered {n0} -> {len(df)} responses "
          f"({filters_label(finished, max_start_date, min_start_date, require_consent)})")
    return df


def _answered(value) -> bool:
    return not (pd.isna(value) or str(value).strip() in NO_ANSWER)


def norm_name(s):
    """Name key: ASCII, lowercase, letters and single spaces only (None if empty)."""
    if pd.isna(s):
        return None
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z ]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip() or None


def norm_country(s):
    """Canonical country name of either source (`COUNTRY_ALIASES`, else title case)."""
    if pd.isna(s):
        return None
    key = re.sub(r"\s+", " ", str(s).strip().lower())
    if key in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[key]
    key = re.sub(r"\s*\(.*\)$", "", key).strip()
    return COUNTRY_ALIASES.get(key, key.title())


def survey_names(df: pd.DataFrame) -> pd.DataFrame:
    """response_id, survey_name, name_key of the responses that typed a name."""
    s = df[["_recordId", SURVEY_NAME_COL]].rename(
        columns={"_recordId": "response_id", SURVEY_NAME_COL: "survey_name"})
    s = s[s["survey_name"].notna() & ~s["survey_name"].str.strip().isin(NO_ANSWER)]
    s = s.assign(name_key=s["survey_name"].map(norm_name))
    return s.dropna(subset=["name_key"])


def survey_field(df: pd.DataFrame, labels_dir: str | Path = LABELS_DIR) -> list:
    """AC9 main research area as text ("<area>: <free text>" when given)."""
    path = Path(labels_dir) / "AC9.json"
    labels = json.loads(path.read_text()) if path.is_file() else {}
    if not labels:
        print(f"Warning: {path} not found, AC9 stored as answer codes; create it with "
              "code/scripts_py/batch_qualtrics_codes.py AC9 and rebuild the match (--rebuild-match)")
    out = []
    for code, other in zip(df[FIELD_COL], df[FIELD_OTHER_COL]):
        if not _answered(code):
            out.append(None)
            continue
        text = labels.get(str(code), f"code {code}")
        if _answered(other):
            text += f": {str(other).strip()}"
        out.append(text)
    return out


def survey_answers(df: pd.DataFrame, labels_dir: str | Path = LABELS_DIR) -> pd.DataFrame:
    """Self-reported evidence and SD1/SD3/SD4/SD7 answers (as text), per response."""
    out = pd.DataFrame({"response_id": df["_recordId"].values})
    for col, src in SURVEY_EVIDENCE.items():
        out[col] = [x if _answered(x) else None for x in df[src].values]
    for col, (q, src) in SURVEY_ANSWERS.items():
        labels = read_labels(q, labels_dir)
        out[col] = [None if pd.isna(v) else ", ".join(labels.get(c, c) for c in str(v).split(","))
                    for v in df[src]]
    out["survey_field"] = survey_field(df, labels_dir)
    return out


# ---------------------------------------------------------------------------
# Name match: survey response <-> email-metadata candidates
# ---------------------------------------------------------------------------
def build_match(df: pd.DataFrame, export_name: str, filters: str,
                metadata_tar: str | Path = TARGETED_METADATA,
                match_file: str | Path = NAME_MATCH_FILE) -> pd.DataFrame:
    """Match every named response of (filtered) ``df`` to its email-metadata
    candidates and save it to ``match_file``.

    One row per (response, candidate): response_id, survey_* (self-reported),
    name_key, candidate (1..n), n_candidates, em_<EM_COLS>, survey_export, filters.
    """
    names = survey_names(df)
    keys = set(names["name_key"])
    print(f"Scanning email metadata for {len(keys)} survey names ...")
    with tarfile.open(metadata_tar) as t:
        member = [m for m in t.getnames() if m.endswith(".csv")][0]
        hits = []
        for chunk in pd.read_csv(t.extractfile(member), dtype=str, chunksize=500_000,
                                 usecols=EM_COLS):
            chunk["name_key"] = chunk["fullname"].map(norm_name)
            hits.append(chunk[chunk["name_key"].isin(keys)])
    em = pd.concat(hits, ignore_index=True).rename(columns={c: f"em_{c}" for c in EM_COLS})

    match = names.merge(survey_answers(df), on="response_id", how="left")
    match = match.merge(em, on="name_key", how="inner")
    match.insert(3, "candidate", match.groupby("response_id").cumcount() + 1)
    match.insert(4, "n_candidates", match.groupby("response_id")["candidate"].transform("size"))
    match["survey_export"] = export_name
    match["filters"] = filters

    os.makedirs(os.path.dirname(str(match_file)) or ".", exist_ok=True)
    match.to_parquet(match_file, index=False)
    print(f"Cached {len(match)} (response, candidate) rows for "
          f"{match['response_id'].nunique()} of {len(names)} named responses "
          f"({match.shape[1]} columns) -> {match_file}")
    return match


def load_match(df: pd.DataFrame, export_name: str, filters: str,
               metadata_tar: str | Path = TARGETED_METADATA,
               match_file: str | Path = NAME_MATCH_FILE, rebuild: bool = False) -> pd.DataFrame:
    """The match table, (re)built when missing, outdated, made from another
    export or with other filters, or when ``rebuild``."""
    if os.path.isfile(match_file) and not rebuild:
        match = pd.read_parquet(match_file)
        expected = ({"response_id", "survey_name", "survey_field", "survey_export", "filters"}
                    | set(SURVEY_EVIDENCE) | set(SURVEY_ANSWERS) | {f"em_{c}" for c in EM_COLS})
        if not expected <= set(match):
            print(f"{match_file} has an older format; rebuilding ...")
        elif match["survey_export"].iloc[0] != export_name:
            print(f"{match_file} was built from another survey export "
                  f"({match['survey_export'].iloc[0]}); rebuilding ...")
        elif match["filters"].iloc[0] != filters:
            print(f"{match_file} was built with other filters "
                  f"({match['filters'].iloc[0]}); rebuilding ...")
        else:
            print(f"Loaded email-metadata match ({len(match)} rows) from {match_file}")
            return match
    return build_match(df, export_name, filters, metadata_tar, match_file)


def collapse_matches(match: pd.DataFrame) -> pd.DataFrame:
    """One row per response; attributes on which the candidates disagree -> None.
    ``n_emails`` > 1: homonyms, or one author with several addresses."""
    def collapse(s):
        vals = s.dropna().unique()
        return vals[0] if len(vals) == 1 else None
    return match.groupby("response_id").agg(
        em_country=("em_country", collapse),
        em_inferred_gender=("em_inferred_gender", collapse),
        em_inferred_race=("em_inferred_race", collapse),
        n_emails=("em_email", "nunique")).reset_index()


def matched_responses(df: pd.DataFrame, match: pd.DataFrame,
                      unique_candidates: bool = False) -> pd.DataFrame:
    """Collapsed match of the responses in (filtered) ``df``, with a report;
    ``unique_candidates`` keeps those with one candidate email only."""
    named = survey_names(df)
    out = collapse_matches(match[match["response_id"].isin(named["response_id"])])
    amb = (out["n_emails"] > 1).sum()
    print(f"Responses with a typed name: {len(named)} of {len(df)}; matched to "
          f"the email metadata: {len(out)}")
    print(f"  with >1 candidate email (possible homonyms): {amb} "
          f"({amb / max(len(out), 1):.1%})")
    shared = named[named["response_id"].isin(out["response_id"])]["name_key"].duplicated(keep=False).sum()
    if shared:
        print(f"  sharing their name with another response: {shared}")
    if unique_candidates:
        out = out[out["n_emails"] == 1]
        print(f"  --unique-candidates: keeping {len(out)} with one candidate email")
    return out


def share_correct(labels: pd.Series, what: str):
    """Print the share of "correct" among correct + incorrect labels, with a
    Wilson 95% CI; returns the share (None without decided labels)."""
    n_ok = (labels == "correct").sum()
    decided = n_ok + (labels == "incorrect").sum()
    if not decided:
        return None
    p = n_ok / decided
    lo, hi = wilson_ci(n_ok, decided)
    print(f"  share correct, {what} (n={decided}, excl. unsure): {p:.1%} "
          f"[95% CI {lo:.1%} - {hi:.1%}]")
    return p


def report_match_accuracy(annotation_path: str | Path, response_ids) -> None:
    """Name-match accuracy from the manual annotation, on the compared responses."""
    ann = pd.read_csv(annotation_path, dtype={"label": str})
    ann = ann[ann["response_id"].isin(set(response_ids)) & ann["label"].notna()]
    print(f"Name-match accuracy from {annotation_path} "
          f"({len(ann)} labeled responses in this comparison):")
    share_correct(ann["label"], "all labels")
    blind = ann["saw_demographics"].astype(str).str.lower() == "false"
    share_correct(ann.loc[blind, "label"], "blind labels")


# ---------------------------------------------------------------------------
# Reported vs inferred
# ---------------------------------------------------------------------------
def survey_series(df: pd.DataFrame, question: str, labels: dict) -> pd.Series:
    """Survey answers as labels; several ethnicities (SD7) -> "Multiple"."""
    s = df[QUALTRICS_COLUMNS[question]].dropna()
    if question == "SD7":
        return s.map(lambda v: labels.get(v, "Multiple") if "," not in v else "Multiple")
    return s.map(labels)


def compare(question: str, df: pd.DataFrame, matched: pd.DataFrame,
            labels_dir: str | Path = LABELS_DIR) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Reported (``survey``) and inferred (``meta``) value per matched response,
    and the classification metrics on the substantive pairs (printed)."""
    survey = survey_series(df, question, read_labels(question, labels_dir))
    data = pd.DataFrame({"survey": survey}).join(
        df["_recordId"].rename("response_id")).merge(matched, on="response_id")

    # both sides in the survey's categories
    attribute = COMPARED[question]
    if attribute == "gender":
        data["meta"] = data["em_inferred_gender"].map(GENDER_MAP)
    elif attribute == "ethnicity":
        data["meta"] = data["em_inferred_race"].map(RACE_MAP)
    else:
        data["meta"] = data["em_country"].map(norm_country)
        data["survey"] = data["survey"].map(lambda v: v if v in RESIDUALS else norm_country(v))
    data = data.dropna(subset=["survey", "meta"])
    print(f"{question}: {len(data)} respondents with survey answer + metadata")

    # metrics on substantive categories only
    ok = data[~data["survey"].isin(RESIDUALS) & ~data["meta"].isin(RESIDUALS)]
    print(f"{question}: metrics on {len(ok)} comparable pairs "
          f"({len(data) - len(ok)} excluded: residual/unknown categories)")
    metrics = classification_metrics(ok["survey"], ok["meta"])
    with pd.option_context("display.float_format", "{:.3f}".format):
        print(metrics.to_string(index=False))
    return data, metrics


def confusion_counts(data: pd.DataFrame) -> pd.DataFrame:
    """Counts of reported (rows) x inferred (columns), residual categories included."""
    return pd.crosstab(data["survey"], data["meta"]).rename_axis(index="reported", columns="inferred")


def align_distributions(s_counts: pd.Series, m_counts: pd.Series,
                        top_coverage: float | None = None) -> pd.DataFrame:
    """% of two count distributions over their shared categories (columns
    ``survey`` and ``metadata``).

    With ``top_coverage``, categories needed to reach that share on EITHER
    side are kept and the rest summed into "Others". Categories run from the
    largest share down (ties alphabetically); residual categories go last.
    """
    s_pct = s_counts / s_counts.sum() * 100
    m_pct = m_counts / m_counts.sum() * 100
    all_cats = sorted(set(s_pct.index) | set(m_pct.index))   # ties stay in alphabetical order
    cats_res = [c for c in all_cats if c in RESIDUALS]
    cats_main = [c for c in all_cats if c not in RESIDUALS]
    cats_main.sort(key=lambda c: -max(s_pct.get(c, 0.0), m_pct.get(c, 0.0)))
    if top_coverage:
        keep = set()
        for pct in (s_pct, m_pct):
            cum = 0.0
            for c in pct.drop(cats_res, errors="ignore").sort_values(ascending=False).index:
                if cum >= top_coverage * 100 and keep:
                    break
                keep.add(c)
                cum += pct[c]
        rest = [c for c in cats_main if c not in keep]
        if rest:
            s_pct = pd.concat([s_pct.drop(rest, errors="ignore"),
                               pd.Series({"Others": s_pct.reindex(rest).fillna(0).sum()})])
            m_pct = pd.concat([m_pct.drop(rest, errors="ignore"),
                               pd.Series({"Others": m_pct.reindex(rest).fillna(0).sum()})])
            cats_main = [c for c in cats_main if c in keep] + ["Others"]
    cats = cats_main + cats_res
    return pd.DataFrame({"survey": s_pct.reindex(cats, fill_value=0),
                         "metadata": m_pct.reindex(cats, fill_value=0)})
