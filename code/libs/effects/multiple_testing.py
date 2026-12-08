"""Benjamini-Hochberg correction of the Figure 3 interaction tests.

Figure 3 tests 80 interactions (20 lines x 4 cultural dimensions). The
interaction-test file (fig3_pvalues_all_panels.csv) carries each test's exact
uncorrected p (``p_value``) and its BH-adjusted p over all 80 tests
(``q_value``); BH changes no estimate, only the threshold.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from libs.effects.contrasts import line_id
from libs.utils.constants import ALPHA, PANEL_LABELS

STATUSES = ("significant", "lost after BH", "not significant")


def bh_table(pvalues_file: str | Path, alpha: float = ALPHA) -> pd.DataFrame:
    """Uncorrected and BH-adjusted p-value of every Figure 3 line.

    ``p`` and ``p_bh`` are the file's exact ``p_value`` and ``q_value`` (its
    ``p`` and ``p_BH`` are rounded for display, e.g. "< .001"); ``sig_raw`` /
    ``sig_bh`` compare them with ``alpha``. ``status``: "significant" after BH,
    "lost after BH" (only uncorrected p < alpha), or "not significant".
    """
    df = pd.read_csv(pvalues_file)
    df["p"], df["p_bh"] = df["p_value"], df["q_value"]
    df["dimension"] = df["panel"].map(PANEL_LABELS)
    df["line"] = [line_id(s, c) for s, c in zip(df["Predictor"], df["Contrast"])]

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
