#!/usr/bin/env python3
r"""Manually check a random sample of survey-response <-> email-metadata matches.

The match file (built by batch_compare_reported_vs_inferred_demographics.py)
links each analysed survey response -- those passing the comparison's
filters -- to the invited corresponding authors whose normalized full name
equals the name the respondent typed in the survey (exact match). A response
can have several candidates (same name, different emails). This script
reads only that file:

  1. prints a summary of the match file;
  2. draws `--size` random responses from it with `--seed`, or loads the
     sample if the annotation file already exists and resumes where you
     left off;
  3. shows each sampled response in two clearly separated blocks and asks
     whether the respondent and the candidate are the same PERSON:
       SURVEY (self-reported)  what the respondent typed: full name,
                               institution (AC7) and the profile links
                               they gave (ORCID, Google Scholar, ...)
       EMAIL METADATA          the numbered candidates among the invited
                               authors: name, email, affiliation country,
                               organizations, topics, publication years

By default only identity evidence is shown. The demographics -- SD1, SD4,
SD7 answers in the survey and inferred gender/race/ethnicity in the email
metadata -- are what the match is used to evaluate, so judging by them is
partly circular; they can still help with homonyms, so press [d] to reveal
them for one response (or pass --show-demographics). Each label records
`saw_demographics`, so accuracy can be computed on blind labels only.

When a response has several candidates and you answer "correct", you are
asked which candidate(s) are the respondent (`matched_candidates`).

Every answer is saved immediately to
  <out-dir>/<match file stem>_annotation_size<size>.csv
Pass that file to the comparison script with --annotation.

Example (from the repository root):
  python code/scripts/annotate_name_matches.py --seed 42 --size 100
"""

import argparse
import os
import shutil
import sys
import textwrap
from datetime import datetime

import pandas as pd

from batch_compare_reported_vs_inferred_demographics import (
    MATCH_DIR, MATCH_FILE, NO_ANSWER, share_correct)

LABELS = {"c": "correct", "i": "incorrect", "u": "unsure"}

# Match-file columns shown for the sampled response (self-reported).
SURVEY_FIELDS = [
    ("survey_name", "full name (ND1)"),
    ("survey_institution", "institution (AC7)"),
    ("survey_field", "research area (AC9)"),
    ("survey_orcid", "ORCID"),
    ("survey_google_scholar", "Google Scholar"),
    ("survey_researchgate", "ResearchGate"),
    ("survey_web_of_science", "Web of Science"),
    ("survey_scopus", "Scopus"),
]
SURVEY_DEMOGRAPHICS = [
    ("survey_gender", "gender (SD1)"),
    ("survey_country_birth", "country of birth (SD3)"),
    ("survey_country_residence", "country of residence (SD4)"),
    ("survey_ethnicity", "ethnicity (SD7)"),
]

# Match-file columns shown for each candidate (email metadata).
METADATA_FIELDS = [
    ("em_fullname", "name"),
    ("em_email", "email"),
    ("em_country", "affiliation country"),
    ("em_countries", "all countries"),
    ("em_organizations", "organizations"),
    ("em_topics", "topics"),
    ("em_pubyears", "publication years"),
]
METADATA_DEMOGRAPHICS = [
    ("em_inferred_gender", "inferred gender"),
    ("em_inferred_race", "inferred race"),
    ("em_inferred_ethnicity_fullname", "inferred ethnicity"),
]


def style(text, code):
    return f"\033[{code}m{text}\033[0m" if sys.stdout.isatty() else text


def fmt_value(v, max_chars):
    s = str(v).replace("||", " | ")
    return s if len(s) <= max_chars else s[:max_chars - 1] + "…"


def print_fields(row, fields, max_chars, indent=4):
    width = shutil.get_terminal_size((100, 20)).columns
    label_w = max(len(lab) for _, lab in fields) + 2
    fields = [(c, lab) for c, lab in fields if c in row]
    for col, lab in fields:
        v = row.get(col)
        if v is None or pd.isna(v) or str(v).strip() in NO_ANSWER | {"nan", "[]"}:
            continue
        lines = textwrap.wrap(fmt_value(v, max_chars),
                              max(width - indent - label_w, 30))
        print(" " * indent + f"{lab + ':':<{label_w}}" + lines[0])
        for ln in lines[1:]:
            print(" " * (indent + label_w) + ln)


# Match file
# ---------------------------------------------------------------------------
def summarize(m):
    per_resp = m.groupby("response_id")
    n_cand = per_resp.size()
    n_emails = per_resp["em_email"].nunique()
    print(style("Match file summary", "1"))
    print(f"  survey export:                {m['survey_export'].iloc[0]}")
    print(f"  filters:                      {m['filters'].iloc[0]}")
    print(f"  matched responses:            {m['response_id'].nunique()}")
    print(f"  (response, candidate) rows:   {len(m)}")
    print(f"  distinct names / emails:      {m['name_key'].nunique()} / "
          f"{m['em_email'].nunique()}")
    print(f"  responses with >1 candidate email: {(n_emails > 1).sum()} "
          f"({(n_emails > 1).mean():.1%})  <- possible homonyms")
    bins = n_cand.clip(upper=5).value_counts().sort_index()
    print("  candidates per response:      " + ", ".join(
        f"{'5+' if k == 5 else k}: {v}" for k, v in bins.items()))
    print()


# Sample / annotation file
# ---------------------------------------------------------------------------
def load_or_draw_sample(path, match, seed, size):
    if os.path.isfile(path):
        ann = pd.read_csv(path, dtype={"label": str, "note": str,
                                       "matched_candidates": str})
        if "survey_name" not in ann:
            sys.exit(f"{path} is from an older format. Move it away to draw "
                     "a new sample.")
        if int(ann["seed"].iloc[0]) != seed:
            sys.exit(f"{path} was drawn with seed {ann['seed'].iloc[0]}, not "
                     f"{seed}. Use that seed to resume, or another --out-dir "
                     f"for a new sample.")
        print(f"Loaded existing sample ({len(ann)} responses, "
              f"{ann['label'].notna().sum()} labeled) from {path}")
        return ann
    pool = pd.Series(sorted(match["response_id"].unique()))
    if size > len(pool):
        sys.exit(f"--size {size} exceeds the {len(pool)} matched responses")
    sample = pool.sample(n=size, random_state=seed).tolist()
    grouped = match.groupby("response_id")
    ann = pd.DataFrame({
        "order": range(1, size + 1),
        "seed": seed,
        "response_id": sample,
        "survey_name": [grouped.get_group(r)["survey_name"].iloc[0]
                        for r in sample],
        "n_candidates": [len(grouped.get_group(r)) for r in sample],
        "em_emails": ["; ".join(grouped.get_group(r)["em_email"].dropna().unique())
                      for r in sample],
        "label": pd.NA,
        "matched_candidates": pd.NA,
        "saw_demographics": pd.NA,
        "note": pd.NA,
        "annotated_at": pd.NA,
    })
    save(ann, path)
    print(f"Drew a new sample of {size} responses (seed {seed}) -> {path}")
    return ann


def save(ann, path):
    tmp = path + ".tmp"
    ann.to_csv(tmp, index=False)
    os.replace(tmp, path)


def tally(ann):
    counts = ann["label"].value_counts()
    done = int(counts.sum())
    print(style(f"Labeled {done}/{len(ann)}", "1") + "  " + ", ".join(
        f"{lab}={counts.get(lab, 0)}" for lab in LABELS.values()))
    share_correct(ann["label"], "all labels")
    blind = ann["saw_demographics"].astype(str).str.lower() == "false"
    share_correct(ann.loc[blind, "label"], "blind labels")


# Interactive loop
# ---------------------------------------------------------------------------
def show(i, ann, match, max_chars, clear, demographics=False):
    if clear and sys.stdout.isatty():
        print("\033[2J\033[H", end="")
    row = ann.iloc[i]
    rid = row["response_id"]
    cands = match[match["response_id"] == rid].sort_values("candidate")
    done = ann["label"].notna().sum()
    print(style(f"[{i + 1}/{len(ann)}]  {row['survey_name']}", "1;36")
          + f"   (labeled {done}/{len(ann)})")
    if pd.notna(row["label"]):
        print(style(f"  current label: {row['label']}", "33"))

    print(style(f"\n  SURVEY (self-reported by respondent {rid})", "1;32"))
    print_fields(cands.iloc[0], SURVEY_FIELDS
                 + (SURVEY_DEMOGRAPHICS if demographics else []), max_chars)

    meta_fields = METADATA_FIELDS + (METADATA_DEMOGRAPHICS if demographics else [])
    n_emails = cands["em_email"].nunique()
    warn = style(f"  -- {n_emails} different emails: possible homonyms", "33") \
        if n_emails > 1 else ""
    print(style(f"\n  EMAIL METADATA (invited authors with this name: "
                f"{len(cands)} candidate{'s' if len(cands) > 1 else ''})",
                "1;35") + warn)
    for _, m in cands.iterrows():
        print(f"  - candidate {m['candidate']}")
        print_fields(m, meta_fields, max_chars)
    if demographics:
        print(style("\n  (demographics shown; inferred = predicted from the "
                    "name, not self-reported)", "33"))
    print()
    return len(cands)


def annotate(ann, path, match, max_chars, clear, always_demo):
    todo = ann.index[ann["label"].isna()].tolist()
    i = todo[0] if todo else None
    if i is None:
        print("All responses in this sample are labeled.")
        return
    history = []
    revealed = always_demo
    while i is not None:
        n_cands = show(i, ann, match, max_chars, clear, revealed)
        ans = input("Same person?  [c]orrect  [i]ncorrect  [u]nsure  "
                    "[n]ote+label  " + ("" if revealed else "[d]emographics  ")
                    + "[s]kip  [b]ack  [q]uit > ").strip().lower()
        if ans == "q":
            break
        if ans == "d":
            revealed = True
            continue
        if ans == "b":
            if history:
                i = history.pop()
                revealed = always_demo
            continue
        if ans == "s":
            history.append(i)
            i = next((j for j in range(i + 1, len(ann))
                      if pd.isna(ann.at[j, "label"])), None)
            revealed = always_demo
            continue
        note = None
        if ans == "n":
            note = input("note > ").strip() or None
            ans = input("label [c/i/u] > ").strip().lower()
        if ans not in LABELS:
            continue
        matched = pd.NA
        if ans == "c" and n_cands > 1:
            matched = input(f"which candidate(s) 1-{n_cands} are this person? "
                            "(e.g. 1,3; Enter = can't tell) > "
                            ).strip().replace(" ", "") or pd.NA
        ann.at[i, "label"] = LABELS[ans]
        ann.at[i, "matched_candidates"] = matched
        ann.at[i, "saw_demographics"] = revealed
        if note:
            ann.at[i, "note"] = note
        ann.at[i, "annotated_at"] = datetime.now().isoformat(timespec="seconds")
        save(ann, path)
        history.append(i)
        revealed = always_demo
        i = next((j for j in list(range(i + 1, len(ann))) + list(range(0, i))
                  if pd.isna(ann.at[j, "label"])), None)
    print()
    tally(ann)
    print(f"Saved to {path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", required=True, type=int,
                    help="Random seed for drawing the sample")
    ap.add_argument("--size", required=True, type=int,
                    help="Number of matched responses to sample")
    ap.add_argument("--match-file", default=os.path.join(MATCH_DIR, MATCH_FILE),
                    help="Response <-> email-metadata match parquet, built by "
                         "the comparison script. Default: %(default)s")
    ap.add_argument("--out-dir", default=MATCH_DIR,
                    help="Directory for <match stem>_annotation_size<size>.csv "
                         "(created if missing; it holds names and emails, so "
                         "keep it out of results/). Default: %(default)s")
    ap.add_argument("--max-chars", default=300, type=int,
                    help="Truncate long fields (topics, organizations) to this "
                         "many characters. Default: %(default)s")
    ap.add_argument("--show-demographics", action="store_true",
                    help="Always show the SD1/SD4/SD7 answers and the inferred "
                         "gender, race and ethnicity (otherwise press [d] per "
                         "response). Labels are then recorded with "
                         "saw_demographics=True")
    ap.add_argument("--no-clear", action="store_true",
                    help="Do not clear the screen between responses")
    ap.add_argument("--summary-only", action="store_true",
                    help="Print the match-file summary (and the labels so far, "
                         "if the annotation file exists) and exit")
    args = ap.parse_args()
    if os.path.exists(args.out_dir) and not os.path.isdir(args.out_dir):
        ap.error(f"--out-dir must be a directory, got existing file: {args.out_dir}")
    if os.path.splitext(args.out_dir)[1]:
        ap.error(f"--out-dir must be a directory, not a file name: {args.out_dir}")

    if not os.path.isfile(args.match_file):
        sys.exit(f"{args.match_file} not found. Run "
                 "batch_compare_reported_vs_inferred_demographics.py once to "
                 "build it.")
    match = pd.read_parquet(args.match_file)
    if not {"survey_institution", "filters"} <= set(match):
        sys.exit(f"{args.match_file} has an older format. Rebuild it by running "
                 "batch_compare_reported_vs_inferred_demographics.py once.")
    summarize(match)

    stem = os.path.splitext(os.path.basename(args.match_file))[0]
    path = os.path.join(args.out_dir, f"{stem}_annotation_size{args.size}.csv")
    if args.summary_only:
        if os.path.isfile(path):
            tally(pd.read_csv(path, dtype={"label": str}))
        return
    os.makedirs(args.out_dir, exist_ok=True)
    ann = load_or_draw_sample(path, match, args.seed, args.size)
    input("\nPress Enter to start annotating ...")
    try:
        annotate(ann, path, match, args.max_chars, not args.no_clear,
                 args.show_demographics)
    except (KeyboardInterrupt, EOFError):
        print()
        tally(ann)
        print(f"Interrupted; answers so far are saved in {path}")


if __name__ == "__main__":
    main()
