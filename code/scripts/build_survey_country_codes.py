#!/usr/bin/env python3
"""Map the Qualtrics country answers (SD3 birth, SD4 residence) to ISO country codes.

Reads the answer options in data/survey/labels/SD3.json and SD4.json (Qualtrics
code -> country name; both questions share one list) and writes
data/survey/labels/qualtrics_country_codes.csv with columns

  qualtrics_code   answer code in the Qualtrics export (e.g. 187, -99)
  qualtrics_label  country name as shown in the survey ("United States of America")
  country_code     ISO 3166-1 alpha-3 ("USA"); empty for non-answers
  country_name     ISO name ("United States")
  country_short    display name ("United States")

Join survey data to the country indices (results/countries/) on country_code:
names differ between the two (e.g. "Palestine State" vs "Palestine, State of").
Names are resolved with libs.country (see code/libs/country/normalize.py); the
script stops if a country option cannot be resolved, so a new Qualtrics
spelling gets an alias there instead of a silent gap.

Example:
  python code/scripts/build_survey_country_codes.py
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # <root>/code/scripts/this_file.py
sys.path.insert(0, str(ROOT / "code"))
from libs.country import standardize_countries  # noqa: E402

LABELS_DIR = ROOT / "data" / "survey" / "labels"
QUESTIONS = ("SD3", "SD4")
# Answer options that are not countries (left without a code).
NON_ANSWERS = {"No answer", "Prefer not to disclose", "Prefer not to answer", "Other"}


def load_options(labels_dir: Path) -> dict[str, str]:
    """Qualtrics code -> label, checking that all QUESTIONS share one list."""
    lists = {q: json.loads((labels_dir / f"{q}.json").read_text()) for q in QUESTIONS}
    first, *rest = lists.values()
    for q, options in zip(QUESTIONS[1:], rest):
        if options != first:
            raise SystemExit(f"{q}.json and {QUESTIONS[0]}.json have different country options")
    return first


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--labels-dir", type=Path, default=LABELS_DIR)
    ap.add_argument("--out", type=Path, default=LABELS_DIR / "qualtrics_country_codes.csv")
    args = ap.parse_args()

    options = load_options(args.labels_dir)
    table = standardize_countries(options.values())
    table.insert(0, "qualtrics_code", list(options))
    table = table.rename(columns={"country_original": "qualtrics_label"})

    unresolved = table[table["country_code"].isna() & ~table["qualtrics_label"].isin(NON_ANSWERS)]
    if not unresolved.empty:
        raise SystemExit("No ISO code for: " + ", ".join(unresolved["qualtrics_label"])
                         + "\nAdd an alias in code/libs/country/normalize.py (COUNTRY_ALIASES).")

    table.to_csv(args.out, index=False)
    n_countries = int(table["country_code"].notna().sum())
    print(f"Saved {args.out.relative_to(ROOT)}: {n_countries} countries, "
          f"{len(table) - n_countries} non-answers")


if __name__ == "__main__":
    main()
