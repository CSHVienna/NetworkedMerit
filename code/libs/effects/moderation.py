"""Summary of Figure 3: how much each line changes along each cultural dimension.

For every line (signal level, e.g. R1+) and dimension, the predicted
probability of selection at two points of the index and their difference:

* `change_at_sd`: respondent mean - 1 SD and mean + 1 SD
  (`results/pre/predicted_probabilities_mean_sd/`, the Low / High columns of
  the SI tables; how Results reads Figure 3);
* `change_full_range`: lowest- and highest-scoring country, the ends of the
  Figure 3 x-axis (`results/pre/predicted_probabilities/fig3_values_all_panels.csv`;
  how Discussion reads it).

`moderation_summary` adds whether the interaction with the dimension is
significant, uncorrected or after Benjamini-Hochberg (`libs.effects.multiple_testing`).
"""

from pathlib import Path

import pandas as pd

from libs.effects.contrasts import line_id
from libs.effects.loaders import values_file
from libs.utils.constants import ALPHA, CULTURAL_DIMENSIONS, PANEL_LABELS

LOW, HIGH = "Low", "High"   # moderator_level of mean - 1 SD and mean + 1 SD
# The two summaries: name -> what is compared (figure label).
RANGE_LABELS = {"sd": "respondent mean − 1 SD → mean + 1 SD",
                "full": "lowest- → highest-scoring country"}
CHANGE_COLUMNS = ["dimension", "line", "x_low", "x_high", "low", "high", "delta"]


def change_at_sd(values_dir: str | Path) -> pd.DataFrame:
    """Change of every line from respondent mean - 1 SD to mean + 1 SD.

    Columns `CHANGE_COLUMNS`: ``x_low`` / ``x_high`` the index values,
    ``low`` / ``high`` the predicted probabilities, ``delta`` = high - low.
    """
    rows = []
    for key, dim in CULTURAL_DIMENSIONS.items():
        d = pd.read_csv(values_file(values_dir, key))
        d = d[d["moderator_level"].isin([LOW, HIGH])]
        for (signal, contrast), g in d.groupby(["mechanism", "contrast"]):
            at = g.set_index("moderator_level")
            rows.append(dict(dimension=dim.label, line=line_id(signal, contrast),
                             x_low=at.at[LOW, "moderator_value"], x_high=at.at[HIGH, "moderator_value"],
                             low=at.at[LOW, "estimate"], high=at.at[HIGH, "estimate"]))
    out = pd.DataFrame(rows)
    out["delta"] = out["high"] - out["low"]
    return out[CHANGE_COLUMNS]


def change_full_range(values_file: str | Path) -> pd.DataFrame:
    """Change of every line from the lowest- to the highest-scoring country
    (the ends of the Figure 3 x-axis). Same columns as `change_at_sd`."""
    d = pd.read_csv(values_file)
    d["line"] = [line_id(s, c) for s, c in zip(d["facet_label"], d["contrast_label"])]
    rows = []
    for (panel, line), g in d.groupby(["panel", "line"]):
        g = g.sort_values("x")
        rows.append(dict(dimension=PANEL_LABELS[panel], line=line,
                         x_low=g["x"].iloc[0], x_high=g["x"].iloc[-1],
                         low=g["estimate"].iloc[0], high=g["estimate"].iloc[-1]))
    out = pd.DataFrame(rows)
    out["delta"] = out["high"] - out["low"]
    return out[CHANGE_COLUMNS]


def moderation_summary(changes: pd.DataFrame, bh: pd.DataFrame, alpha: float = ALPHA,
                       use_bh: bool = False) -> pd.DataFrame:
    """``changes`` (`change_at_sd` / `change_full_range`) with ``p``, ``p_bh``
    (from ``bh``, the `bh_table` output) and:

    * ``significant``: p < ``alpha``, or BH-adjusted p < ``alpha`` with ``use_bh``;
    * ``lost_after_bh``: significant uncorrected but not after BH (always
      False with ``use_bh``, where those lines are simply not significant).
    """
    out = changes.merge(bh[["dimension", "line", "p", "p_bh"]], on=["dimension", "line"],
                        how="left", validate="one_to_one")
    if out["p"].isna().any():
        raise KeyError(f"no p-value for {out.loc[out['p'].isna(), ['dimension', 'line']].values.tolist()}")
    raw, adjusted = out["p"] < alpha, out["p_bh"] < alpha
    out["significant"] = adjusted if use_bh else raw
    out["lost_after_bh"] = False if use_bh else raw & ~adjusted
    return out
