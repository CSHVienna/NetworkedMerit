"""Benjamini-Hochberg correction of the Figure 3 interaction tests.

Figure 3 tests 80 interactions (20 lines x 4 cultural dimensions). BH is
applied within each dimension; it changes no estimate, only the threshold.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from libs.effects.contrasts import line_id
from libs.utils.constants import ALPHA, PANEL_LABELS
from libs.utils.stats import benjamini_hochberg, p_from_z

STATUSES = ("significant", "lost after BH", "not significant")
OUTPUT_COLUMNS = ["dimension", "line", "Predictor", "Contrast", "Estimate", "Robust SE",
                  "z", "p", "p_bh", "status"]


def bh_table(pvalues_file: str | Path, alpha: float = ALPHA) -> pd.DataFrame:
    """Uncorrected and BH-adjusted p-value of every Figure 3 line.

    The file's ``p`` is rounded (e.g. "< .001"), so it is recomputed exactly
    from ``z``. ``status``: "significant" after BH, "lost after BH" (only
    uncorrected p < alpha), or "not significant".
    """
    df = pd.read_csv(pvalues_file)
    df["p"] = [p_from_z(z) for z in df["z"]]
    df["dimension"] = df["panel"].map(PANEL_LABELS)
    df["line"] = [line_id(s, c) for s, c in zip(df["Predictor"], df["Contrast"])]

    # BH within each dimension
    df["p_bh"] = df.groupby("dimension")["p"].transform(benjamini_hochberg)
    df["sig_raw"] = df["p"] < alpha
    df["sig_bh"] = df["p_bh"] < alpha
    df["status"] = np.select([df.sig_bh, df.sig_raw], STATUSES[:2], STATUSES[2])
    return df


def bh_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Tests and significant lines (uncorrected, BH) per dimension, plus a total."""
    summary = (df.groupby("dimension", sort=False)
                 .agg(tests=("p", "size"), uncorrected=("sig_raw", "sum"), BH=("sig_bh", "sum")))
    summary.loc["Total"] = summary.sum()
    return summary
