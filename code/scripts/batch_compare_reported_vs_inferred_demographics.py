#!/usr/bin/env python3
r"""Contrast self-reported survey demographics with inferred email metadata.

Compares SD1 (gender), SD4 (country of residence) and SD7 (ethnicity) from
the Qualtrics export against the corresponding-authors email metadata
(`country`, `inferred_gender`, `inferred_race`).

Linking: the survey has no email or recipient field, so responses are
linked by name only. The full name each respondent typed in the survey
(ND1 "Full name", SURVEY_NAME_COL) is normalized (ASCII, lowercase, letters
only) and must equal the normalized `fullname` of an invited author in the
email metadata -- an exact match, no fuzzy matching.

The match is saved as MATCH_FILE in --match-dir with one row per (response,
candidate email-metadata row), for the responses that pass the filters
(--finished, start dates, consent) -- exactly the ones compared. Columns are
prefixed by source:
  survey_*  self-reported in the survey: survey_name (ND1), the institution
            (AC7), research area (AC9) and profile links typed by the
            respondent, and the SD1/SD3/SD4/SD7 answers as text
  em_*      email metadata of the invited author (em_email, em_fullname,
            em_country, em_organizations, em_inferred_gender, ...;
            em_inferred_* are predictions from the name, not self-reports)
plus response_id, name_key (the normalized name), candidate (1..n),
n_candidates, survey_export and filters. A response with several candidates
(same name, different emails: homonyms, or one author with several
addresses) keeps an attribute only if all candidates agree on it;
--unique-candidates keeps only responses with exactly one candidate email.
The file is rebuilt when the survey export or the filters change, or with
--rebuild-match. annotate_name_matches.py samples it for a check by hand;
pass its output with --annotation to report the match accuracy next to the
metrics.

For each question the script saves a grouped barplot (survey vs metadata
distribution on the matched sample) and prints/saves accuracy, precision,
recall and F1 (self-report treated as ground truth; residual categories
such as "Prefer not to disclose", "Multiple", "Unknown" are excluded from
the metrics but shown in the plot).

Example (from the repository root):
  python code/scripts/batch_compare_reported_vs_inferred_demographics.py \
      "data/survey/responses/Perceptions+of+Network+Fairness+(final)_September+9,+2026_20.59.zip" \
      --question SD4 --finished --unique-candidates --top-coverage 0.9 \
      --annotation data/survey/respondents_metadata/email_metadata_name_match_annotation_size100.csv
"""

import argparse
import json
import math
import os
import re
import tarfile
import textwrap
import unicodedata
import zipfile

import matplotlib.pyplot as plt
import pandas as pd

LABELS_DIR = os.path.join("data", "survey", "labels")

MATCH_DIR = os.path.join("data", "survey", "respondents_metadata")
MATCH_FILE = "email_metadata_name_match.parquet"
METADATA_TAR = os.path.join(
    "data", "survey", "target",
    "emails_corresponding_authors_metadata_nonpublic.csv.tar.gz")

# ND1 "Full name (first name, last name)", typed by the respondent.
SURVEY_NAME_COL = "QID1214053778_1_TEXT"
NO_ANSWER = {"-99", "-98", ""}
# Other self-reported answers stored in the match file as identity evidence
# for annotate_name_matches.py (match-file column -> survey export column).
SURVEY_EVIDENCE = {
    "survey_institution": "QID1214053771_TEXT",       # AC7
    "survey_orcid": "QID1214053778_3_TEXT",           # ND1 profile links
    "survey_google_scholar": "QID1214053778_2_TEXT",
    "survey_researchgate": "QID1214053778_6_TEXT",
    "survey_web_of_science": "QID1214053778_7_TEXT",
    "survey_scopus": "QID1214053778_8_TEXT",
}
# Other answers stored as text in the match file (shown on request by
# annotate_name_matches.py): match-file column -> (label file, export column).
EXTRA_ANSWERS = {"survey_country_birth": ("SD3", "QID1214053702")}
# AC9 "What is the main area of your research?" (labels in AC9.json) and its
# "Other" free text; stored as survey_field.
FIELD_COL = "QID1214053769"
FIELD_OTHER_COL = "QID1214053769_30_TEXT"

# Email-metadata columns kept in the match file (stored with an "em_"
# prefix): identity (email, name parts), the attributes compared with the
# survey, and organizations/topics/pubyears as evidence for annotation.
EM_COLS = ["email", "fullname", "given_name", "family_name", "firstname",
           "lastname", "country", "countries", "organizations", "topics",
           "pubyears", "inferred_gender", "inferred_race",
           "inferred_ethnicity_fullname"]

QUESTION_COLS = {"SD1": "QID1214053700", 
                 "SD4": "QID1214053703",
                 "SD7": "QID1214053706"}
QUESTION_ATTR = {"SD1": "gender", 
                 "SD4": "country", 
                 "SD7": "ethnicity"}
SHORT_NAMES = {"SD1": "gender", 
               "SD4": "country_residence",
               "SD7": "ethnicity"}

# Inferred -> survey category space.
GENDER_MAP = {"male": "Male", "mostly_male": "Male",
              "female": "Female", "mostly_female": "Female",
              "andy": "Unknown", "unknown": "Unknown"}
RACE_MAP = {"white": "White/Caucasian", "api": "Asian", "black": "Black",
            "hispanic": "Hispanic/Latino"}

# Country name variants -> canonical (applied to both sources).
COUNTRY_ALIASES = {
    "united states of america": "United States",
    "united states": "United States",
    "czechia (czech republic)": "Czechia",
    "czech republic": "Czechia",
    "russian federation": "Russia",
    "republic of korea": "South Korea",
    "korea, republic of": "South Korea",
    "korea (south)": "South Korea",
    "iran (islamic republic of)": "Iran",
    "iran, islamic republic of": "Iran",
    "turkiye": "Turkey",
    "türkiye": "Turkey",
    "viet nam": "Vietnam",
    "taiwan, province of china": "Taiwan",
    "hong kong (s.a.r.)": "Hong Kong",
    "hong kong s.a.r.": "Hong Kong",
    "bolivia (plurinational state of)": "Bolivia",
    "venezuela (bolivarian republic of)": "Venezuela",
    "venezuela, bolivarian republic of...": "Venezuela",
    "tanzania, united republic of...": "Tanzania",
    "united republic of tanzania": "Tanzania",
    "moldova, republic of...": "Moldova",
    "republic of moldova": "Moldova",
    "syrian arab republic": "Syria",
    "lao people's democratic republic": "Laos",
    "brunei darussalam": "Brunei",
    "cote d'ivoire": "Ivory Coast",
    "côte d'ivoire": "Ivory Coast",
    "the former yugoslav republic of macedonia": "North Macedonia",
    "macedonia": "North Macedonia",
    "palestine state": "Palestine",
    "state of palestine": "Palestine",
    "eswatini (fmr. \"swaziland\")": "Eswatini",
    "swaziland": "Eswatini",
}

# Categories excluded from accuracy/precision/recall/F1 (kept in the plot).
RESIDUALS = {"Prefer not to disclose", "Prefer not to answer", "Other",
             "Multiple", "Unknown", "No answer"}

SURVEY_COLOR = "#4878a8"
METADATA_COLOR = "#d1854f"
RESIDUAL_ALPHA = 0.45


# Qualtrics export
# ---------------------------------------------------------------------------
def read_export(path):
    """Return (df, question_texts) from a Qualtrics CSV export (.csv or .zip)."""
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".csv")]
            if len(names) != 1:
                raise ValueError(f"Expected exactly one CSV in {path}, found {names}")
            with z.open(names[0]) as f:
                df = pd.read_csv(f, header=[0, 1], dtype=str, low_memory=False)
    else:
        df = pd.read_csv(path, header=[0, 1], dtype=str, low_memory=False)
    question_texts = dict(df.columns)  # column name -> question text
    df.columns = df.columns.get_level_values(0)
    return df, question_texts


# Consent question: respondents must check BOTH boxes ("1,2"); anyone else
# (one box or -99) was branched to the end of the survey with no data.
CONSENT_COL = "QID3554"
CONSENT_VALUE = "1,2"


def filters_label(finished, max_start_date, min_start_date=None):
    """The filter settings as stored in the match file."""
    return (f"finished == {finished}, startDate < {max_start_date}"
            + (f", startDate >= {min_start_date}" if min_start_date else "")
            + ", consent given")


def filter_responses(df, finished, max_start_date, min_start_date=None,
                     require_consent=True):
    n0 = len(df)
    df = df[df["finished"] == str(finished)]
    start = pd.to_datetime(df["startDate"], errors="coerce")
    df = df[start < pd.Timestamp(max_start_date)]
    if min_start_date:
        df = df[start >= pd.Timestamp(min_start_date)]
    if require_consent and CONSENT_COL in df.columns:
        df = df[df[CONSENT_COL] == CONSENT_VALUE]
    print(f"Filtered {n0} -> {len(df)} responses "
          f"(finished == {finished}, startDate < {max_start_date}"
          + (f", startDate >= {min_start_date}" if min_start_date else "")
          + (", consent given" if require_consent else "") + ")")
    return df


def norm_name(s):
    if pd.isna(s):
        return None
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z ]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip() or None


def norm_country(s):
    if pd.isna(s):
        return None
    key = re.sub(r"\s+", " ", str(s).strip().lower())
    if key in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[key]
    key = re.sub(r"\s*\(.*\)$", "", key).strip()
    return COUNTRY_ALIASES.get(key, key.title())


def survey_names(df):
    """response_id, survey_name, name_key for responses that typed a name."""
    s = df[["_recordId", SURVEY_NAME_COL]].rename(
        columns={"_recordId": "response_id", SURVEY_NAME_COL: "survey_name"})
    s = s[s["survey_name"].notna() & ~s["survey_name"].str.strip().isin(NO_ANSWER)]
    s = s.assign(name_key=s["survey_name"].map(norm_name))
    return s.dropna(subset=["name_key"])


def survey_answers(df):
    """Self-reported evidence and SD1/SD4/SD7 answers (as text), per response."""
    out = pd.DataFrame({"response_id": df["_recordId"].values})
    for col, src in SURVEY_EVIDENCE.items():
        v = df[src].values
        out[col] = [None if pd.isna(x) or str(x).strip() in NO_ANSWER else x
                    for x in v]
    answers = {f"survey_{SHORT_NAMES[q]}": (q, QUESTION_COLS[q])
               for q in ("SD1", "SD4", "SD7")} | EXTRA_ANSWERS
    for col, (q, src) in answers.items():
        with open(os.path.join(LABELS_DIR, f"{q}.json")) as f:
            labels = json.load(f)
        out[col] = [None if pd.isna(v) else
                    ", ".join(labels.get(c, c) for c in str(v).split(","))
                    for v in df[src]]
    out["survey_field"] = survey_field(df)
    return out


def survey_field(df):
    """AC9 main research area as text ("Other: <free text>" when given)."""
    path = os.path.join(LABELS_DIR, "AC9.json")
    if os.path.isfile(path):
        with open(path) as f:
            labels = json.load(f)
    else:
        labels = {}
        print(f"Warning: {path} not found, AC9 stored as answer codes; create "
              "it with code/scripts/batch_qualtrics_codes.py AC9 and rebuild "
              "the match (--rebuild-match)")
    out = []
    for code, other in zip(df[FIELD_COL], df[FIELD_OTHER_COL]):
        if pd.isna(code) or str(code).strip() in NO_ANSWER:
            out.append(None)
            continue
        text = labels.get(str(code), f"code {code}")
        if pd.notna(other) and str(other).strip() not in NO_ANSWER:
            text += f": {str(other).strip()}"
        out.append(text)
    return out


def build_match_cache(df, export_name, filters, metadata_tar, cache_path):
    """Match every named response in `df` to its candidate email-metadata rows.

    `df` is the filtered export, so the file holds exactly the responses
    that are compared. One row per (response, candidate): response_id,
    survey_* (self-reported), name_key, candidate (1..n), n_candidates,
    em_<EM_COLS> (email metadata), survey_export and filters.
    """
    names = survey_names(df)
    keys = set(names["name_key"])
    print(f"Scanning email metadata for {len(keys)} survey names ...")
    with tarfile.open(metadata_tar) as t:
        member = [m for m in t.getnames() if m.endswith(".csv")][0]
        f = t.extractfile(member)
        hits = []
        for chunk in pd.read_csv(f, dtype=str, chunksize=500_000,
                                 usecols=EM_COLS):
            chunk["name_key"] = chunk["fullname"].map(norm_name)
            hits.append(chunk[chunk["name_key"].isin(keys)])
    em = pd.concat(hits, ignore_index=True)
    em = em.rename(columns={c: f"em_{c}" for c in EM_COLS})

    match = names.merge(survey_answers(df), on="response_id", how="left")
    match = match.merge(em, on="name_key", how="inner")
    match.insert(3, "candidate", match.groupby("response_id").cumcount() + 1)
    match.insert(4, "n_candidates",
                 match.groupby("response_id")["candidate"].transform("size"))
    match["survey_export"] = export_name
    match["filters"] = filters

    os.makedirs(os.path.dirname(cache_path) or ".", exist_ok=True)
    match.to_parquet(cache_path, index=False)
    print(f"Cached {len(match)} (response, candidate) rows for "
          f"{match['response_id'].nunique()} of {len(names)} named responses "
          f"({match.shape[1]} columns) -> {cache_path}")
    return match


def load_match(df, export_name, filters, metadata_tar=METADATA_TAR,
               match_dir=MATCH_DIR, rebuild=False):
    """The (response, candidate) match table; built if missing or outdated."""
    cache_path = os.path.join(match_dir, MATCH_FILE)
    if os.path.isfile(cache_path) and not rebuild:
        match = pd.read_parquet(cache_path)
        expected = ({"response_id", "survey_name", "survey_field",
                     "survey_export", "filters"}
                    | set(SURVEY_EVIDENCE) | set(EXTRA_ANSWERS)
                    | {f"em_{c}" for c in EM_COLS})
        if not expected <= set(match):
            print(f"{cache_path} has an older format; rebuilding ...")
        elif match["survey_export"].iloc[0] != export_name:
            print(f"{cache_path} was built from another survey export "
                  f"({match['survey_export'].iloc[0]}); rebuilding ...")
        elif match["filters"].iloc[0] != filters:
            print(f"{cache_path} was built with other filters "
                  f"({match['filters'].iloc[0]}); rebuilding ...")
        else:
            print(f"Loaded email-metadata match ({len(match)} rows) "
                  f"from {cache_path}")
            return match
    return build_match_cache(df, export_name, filters, metadata_tar, cache_path)


def collapse_matches(match):
    """One row per response; attributes on which the candidates disagree -> NaN.

    n_emails > 1: several authors share the name (homonyms) or one author
    has several addresses -- the match is less certain.
    """
    def collapse(s):
        vals = s.dropna().unique()
        return vals[0] if len(vals) == 1 else None
    return match.groupby("response_id").agg(
        em_country=("em_country", collapse),
        em_inferred_gender=("em_inferred_gender", collapse),
        em_inferred_race=("em_inferred_race", collapse),
        n_emails=("em_email", "nunique")).reset_index()


def matched_responses(df, match, unique_candidates=False):
    """Collapsed match for the responses in (filtered) `df`, with a report."""
    named = survey_names(df)
    out = collapse_matches(match[match["response_id"].isin(named["response_id"])])
    amb = (out["n_emails"] > 1).sum()
    print(f"Responses with a typed name: {len(named)} of {len(df)}; matched to "
          f"the email metadata: {len(out)}")
    print(f"  with >1 candidate email (possible homonyms): {amb} "
          f"({amb / max(len(out), 1):.1%})")
    shared = named[named["response_id"].isin(out["response_id"])]
    shared = shared["name_key"].duplicated(keep=False).sum()
    if shared:
        print(f"  sharing their name with another response: {shared}")
    if unique_candidates:
        out = out[out["n_emails"] == 1]
        print(f"  --unique-candidates: keeping {len(out)} with one candidate email")
    return out


def share_correct(labels, what):
    """Print the share of 'correct' among correct+incorrect with a Wilson 95% CI."""
    n_ok = (labels == "correct").sum()
    decided = n_ok + (labels == "incorrect").sum()
    if not decided:
        return None
    p = n_ok / decided
    z = 1.96
    centre = (p + z * z / (2 * decided)) / (1 + z * z / decided)
    half = (z * math.sqrt(p * (1 - p) / decided + z * z / (4 * decided ** 2))
            / (1 + z * z / decided))
    print(f"  share correct, {what} (n={decided}, excl. unsure): {p:.1%} "
          f"[95% CI {centre - half:.1%} - {centre + half:.1%}]")
    return p


def report_match_accuracy(annotation_path, response_ids):
    """Match accuracy from the manual annotation, on the compared responses."""
    ann = pd.read_csv(annotation_path, dtype={"label": str})
    ann = ann[ann["response_id"].isin(set(response_ids)) & ann["label"].notna()]
    print(f"Name-match accuracy from {annotation_path} "
          f"({len(ann)} labeled responses in this comparison):")
    share_correct(ann["label"], "all labels")
    blind = ann["saw_demographics"].astype(str).str.lower() == "false"
    share_correct(ann.loc[blind, "label"], "blind labels")


def survey_series(df, question, labels):
    """Survey answers mapped to labels; multi-select -> 'Multiple'."""
    s = df[QUESTION_COLS[question]].dropna()
    if question == "SD7":
        return s.map(lambda v: labels.get(v, "Multiple") if "," not in v
                     else "Multiple")
    return s.map(labels)


def metrics_table(truth, pred):
    """Accuracy plus per-class and averaged precision/recall/F1."""
    classes = sorted(set(truth.unique()) | set(pred.unique()))
    rows = []
    for c in classes:
        tp = ((truth == c) & (pred == c)).sum()
        fp = ((truth != c) & (pred == c)).sum()
        fn = ((truth == c) & (pred != c)).sum()
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        rows.append({"class": c, "support": int((truth == c).sum()),
                     "precision": prec, "recall": rec, "f1": f1})
    m = pd.DataFrame(rows)
    n = len(truth)
    acc = (truth == pred).mean()
    m.loc[len(m)] = {"class": "macro avg", "support": n,
                     "precision": m.precision.mean(), "recall": m.recall.mean(),
                     "f1": m.f1.mean()}
    w = m.iloc[:-1]["support"] / n
    m.loc[len(m)] = {"class": "weighted avg", "support": n,
                     "precision": (m.iloc[:-1].precision * w).sum(),
                     "recall": (m.iloc[:-1].recall * w).sum(),
                     "f1": (m.iloc[:-1].f1 * w).sum()}
    m.loc[len(m)] = {"class": "accuracy", "support": n,
                     "precision": acc, "recall": acc, "f1": acc}
    return m


def align_distributions(s_counts, m_counts, top_coverage=None):
    """Percentage vectors of two count distributions over shared categories.

    With `top_coverage`, categories needed to reach that share on EITHER
    side are kept; the rest are grouped under "Others". Residual categories
    go last. Returns (s_pct, m_pct) indexed by the final category list.
    """
    s_pct = s_counts / s_counts.sum() * 100
    m_pct = m_counts / m_counts.sum() * 100
    all_cats = set(s_pct.index) | set(m_pct.index)
    cats_res = sorted(all_cats & RESIDUALS)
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
    return s_pct.reindex(cats, fill_value=0), m_pct.reindex(cats, fill_value=0)


def plot_contrast(s_counts, m_counts, output, title=None, top_coverage=None,
                  wrap=14, series_labels=("Survey (self-reported)",
                                          "Email metadata (inferred)"),
                  ylabel="Percentage of matched respondents",
                  annotation=None):
    """Grouped barplot: category shares of two count distributions."""
    s, m = align_distributions(s_counts, m_counts, top_coverage)
    cats = list(s.index)

    n = len(cats)
    fig, ax = plt.subplots(figsize=(min(1.6 * n + 2, 16), 4.8))
    x = pd.Series(range(n), index=cats, dtype=float)
    w = 0.38
    for off, vals, color, label in [(-w / 2, s, SURVEY_COLOR, series_labels[0]),
                                    (w / 2, m, METADATA_COLOR, series_labels[1])]:
        alphas = [RESIDUAL_ALPHA if c in RESIDUALS or c == "Others" else 1.0
                  for c in cats]
        for xi, v, a in zip(x + off, vals, alphas):
            ax.bar(xi, v, width=w, color=color, alpha=a,
                   edgecolor="white", linewidth=0.8)
            if v > 0:
                ax.annotate(f"{v:.1f}", (xi, v), ha="center", va="bottom",
                            fontsize=7.5, color="#444444", xytext=(0, 2),
                            textcoords="offset points")
        ax.bar(0, 0, color=color, label=label)

    ax.set_xticks(list(x))
    if n > 8:
        ax.set_xticklabels(cats, rotation=45, ha="right", fontsize=9)
    else:
        ax.set_xticklabels(["\n".join(textwrap.wrap(c, wrap, break_long_words=False))
                            for c in cats])
    ax.set_ylabel(ylabel)
    if title:
        ax.set_title("\n".join(textwrap.wrap(title, 70)))
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="x", length=0)
    ax.yaxis.grid(True, color="#dddddd", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper right")
    if annotation:
        ax.text(0.5, 0.97, annotation, transform=ax.transAxes,
                ha="center", va="top", fontsize=8.5, color="#333333",
                bbox=dict(facecolor="white", alpha=0.85,
                          edgecolor="#cccccc", boxstyle="round,pad=0.4"))

    fig.tight_layout()
    os.makedirs(os.path.dirname(output) or ".", exist_ok=True)
    fig.savefig(output, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved plot to {output}")


def compare(question, df, matched):
    with open(os.path.join(LABELS_DIR, f"{question}.json")) as f:
        labels = json.load(f)
    surv = survey_series(df, question, labels)
    data = pd.DataFrame({"survey": surv}).join(
        df["_recordId"].rename("response_id")).merge(matched, on="response_id")
    attr = QUESTION_ATTR[question]
    if attr == "gender":
        data["meta"] = data["em_inferred_gender"].map(GENDER_MAP)
    elif attr == "ethnicity":
        data["meta"] = data["em_inferred_race"].map(RACE_MAP)
    else:
        data["meta"] = data["em_country"].map(norm_country)
        data["survey"] = data["survey"].map(
            lambda v: v if v in RESIDUALS else norm_country(v))
    data = data.dropna(subset=["survey", "meta"])
    print(f"{question}: {len(data)} respondents with survey answer + metadata")

    ok = data[~data["survey"].isin(RESIDUALS) & ~data["meta"].isin(RESIDUALS)]
    print(f"{question}: metrics on {len(ok)} comparable pairs "
          f"({len(data) - len(ok)} excluded: residual/unknown categories)")
    m = metrics_table(ok["survey"], ok["meta"])
    with pd.option_context("display.float_format", "{:.3f}".format):
        print(m.to_string(index=False))
    return data, m


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv_file", help="Survey responses export (.csv or .zip)")
    ap.add_argument("-q", "--question", required=True, choices=QUESTION_COLS,
                    help="Question id: SD1, SD4 or SD7")
    ap.add_argument("--metadata", default=METADATA_TAR,
                    help="Email metadata of the invited corresponding authors "
                         "(read only when the match file is (re)built). "
                         "Default: %(default)s")
    ap.add_argument("--finished", action="store_true",
                    help="Keep only finished responses (finished == 1); "
                         "without it, only unfinished ones (finished == 0)")
    ap.add_argument("--max-start-date", default="2026-01-01")
    ap.add_argument("--min-start-date", default=None)
    ap.add_argument("--top-coverage", default=None, type=float, metavar="FRAC",
                    help="Plot only: collapse the long tail of categories into a "
                         "single 'Others' bar. FRAC is a fraction in (0, 1], e.g. "
                         "0.9. Categories are ranked by share (largest first) "
                         "separately for the survey and for the email metadata, "
                         "and on each side the top ones are kept until their "
                         "cumulative share reaches FRAC; a category kept by "
                         "EITHER side is shown, all others are summed into "
                         "'Others'. Residual categories (e.g. 'Prefer not to "
                         "disclose', 'Unknown') are never collapsed. Useful for "
                         "SD4 (country), which has many small categories. Does "
                         "not affect the metrics. Default: show all categories.")
    ap.add_argument("--title", nargs="?", const="auto", default=None)
    ap.add_argument("--ext", default="pdf")
    ap.add_argument("--out-dir", default=os.path.join("plots",
                                                      "inference"),
                    help="Directory where the plot is written (created if "
                         "missing; file name is fixed: "
                         "<id>_<name>_vs_metadata[_unique].<ext>). "
                         "Default: %(default)s")
    ap.add_argument("--tables-dir",
                    default=os.path.join("results", "tables", "inference"),
                    help="Directory where the metrics and confusion-count CSVs "
                         "are written (created if missing; file names are "
                         "fixed: <id>_<name>_vs_metadata[_unique]_metrics.csv "
                         "and ..._confusion.csv). "
                         "Default: %(default)s")
    ap.add_argument("--match-dir", default=MATCH_DIR,
                    help=f"Directory of the name-match file ({MATCH_FILE}); "
                         "built there from --metadata if missing, outdated or "
                         "made from another survey export. Default: %(default)s")
    ap.add_argument("--rebuild-match", action="store_true",
                    help="Rebuild the match file even if it is up to date: "
                         "rescans the full email metadata (--metadata) for the "
                         "names typed in the survey (takes a few minutes)")
    ap.add_argument("--unique-candidates", action="store_true",
                    help="Keep only responses whose name has exactly one "
                         "candidate email in the metadata (no homonyms). "
                         "Recommended for SD4. Adds '_unique' to the file names")
    ap.add_argument("--annotation", default=None, metavar="CSV",
                    help="Annotation file from annotate_name_matches.py; prints "
                         "the name-match accuracy on the compared responses")
    args = ap.parse_args()
    if args.top_coverage is not None and not 0 < args.top_coverage <= 1:
        ap.error("--top-coverage must be a fraction in (0, 1], e.g. 0.9")
    for opt in ("out_dir", "tables_dir", "match_dir"):
        d, flag = getattr(args, opt), "--" + opt.replace("_", "-")
        if os.path.exists(d) and not os.path.isdir(d):
            ap.error(f"{flag} must be a directory, got existing file: {d}")
        if os.path.splitext(d)[1]:
            ap.error(f"{flag} must be a directory, not a file name: {d}")
    if args.annotation and not os.path.isfile(args.annotation):
        ap.error(f"--annotation file not found: {args.annotation}")
    os.makedirs(args.out_dir, exist_ok=True)
    os.makedirs(args.tables_dir, exist_ok=True)

    df, question_texts = read_export(args.csv_file)
    df = filter_responses(df, int(args.finished), args.max_start_date,
                          args.min_start_date)
    filters = filters_label(int(args.finished), args.max_start_date,
                            args.min_start_date)
    match = load_match(df, os.path.basename(args.csv_file), filters,
                       args.metadata, args.match_dir, args.rebuild_match)
    matched = matched_responses(df, match, args.unique_candidates)
    data, metrics = compare(args.question, df, matched)
    if args.annotation:
        report_match_accuracy(args.annotation, data["response_id"])

    title = args.title
    if title == "auto":
        text = str(question_texts[QUESTION_COLS[args.question]])
        parts = text.split(" - ")
        title = (parts[1] if len(parts) > 1 else parts[0]) + " — survey vs. inferred"

    stem = (f"{args.question}_{SHORT_NAMES[args.question]}_vs_metadata"
            + ("_unique" if args.unique_candidates else ""))
    output = os.path.join(args.out_dir, f"{stem}.{args.ext.lstrip('.')}")
    plot_contrast(data["survey"].value_counts(), data["meta"].value_counts(),
                  output, title=title, top_coverage=args.top_coverage)
    metrics_path = os.path.join(args.tables_dir, f"{stem}_metrics.csv")
    metrics.to_csv(metrics_path, index=False)
    print(f"Saved metrics to {metrics_path}")
    # Counts of self-reported (rows) x inferred (columns), residual
    # categories included; aggregated, for code/notebooks/4_inference_validation.
    confusion_path = os.path.join(args.tables_dir, f"{stem}_confusion.csv")
    pd.crosstab(data["survey"], data["meta"]).rename_axis(
        index="reported", columns="inferred").to_csv(confusion_path)
    print(f"Saved confusion counts to {confusion_path}")


if __name__ == "__main__":
    main()
