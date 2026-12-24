"""Hand-check of the survey <-> email-metadata name matches (sample drawing).

The interactive labelling lives in code/scripts_py/annotate_name_matches.py.
"""

from pathlib import Path

import pandas as pd

ANNOTATION_COLUMNS = ["label", "matched_candidates", "saw_demographics", "note", "annotated_at"]


def annotation_path(match_file: str | Path, out_dir: str | Path, size: int) -> Path:
    """``<out_dir>/<match file stem>_annotation_size<size>.csv``."""
    return Path(out_dir) / f"{Path(match_file).stem}_annotation_size{size}.csv"


def draw_sample(match: pd.DataFrame, seed: int, size: int) -> pd.DataFrame:
    """Random sample of ``size`` matched responses (reproducible with ``seed``),
    one row each with empty annotation columns."""
    pool = pd.Series(sorted(match["response_id"].unique()))
    if size > len(pool):
        raise ValueError(f"--size {size} exceeds the {len(pool)} matched responses")
    sample = pool.sample(n=size, random_state=seed).tolist()
    grouped = match.groupby("response_id")
    ann = pd.DataFrame({
        "order": range(1, size + 1),
        "seed": seed,
        "response_id": sample,
        "survey_name": [grouped.get_group(r)["survey_name"].iloc[0] for r in sample],
        "n_candidates": [len(grouped.get_group(r)) for r in sample],
        "em_emails": ["; ".join(grouped.get_group(r)["em_email"].dropna().unique())
                      for r in sample],
    })
    for col in ANNOTATION_COLUMNS:
        ann[col] = pd.NA
    return ann
