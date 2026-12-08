"""Read the model estimates behind Figures 2 and 3 and the SI tables.

* `load_fig2`: overall average marginal effects (results/pre/ame/fig2.csv).
* `load_fig3`: predicted probabilities across the cultural dimensions, with a
  significance flag from the interaction tests, uncorrected or BH-adjusted
  (`libs.effects.multiple_testing`).
* `values_file` / `respondent_index_stats` / `respondent_sd_range`: the
  probabilities at the respondent mean -/+ 1 SD of each index
  (results/pre/predicted_probabilities_mean_sd/) and those three index values,
  the Low / Mean / High points of the SI tables and of the Figure 3 range marks.
"""

from pathlib import Path

import pandas as pd

from libs.effects.multiple_testing import bh_table
from libs.utils.constants import ALPHA, CULTURAL_DIMENSIONS, PANEL_LABELS, SIGNAL_GROUPS

LEVELS = {"Low": "low", "Mean": "mean", "High": "high"}   # moderator_level -> column


def load_fig2(path: str | Path) -> pd.DataFrame:
    """Overall AMEs of fig2.csv as ``domain, signal, level, ame, ci_low, ci_high``."""
    return normalize_fig2(pd.read_csv(path))


def normalize_fig2(df: pd.DataFrame) -> pd.DataFrame:
    """fig2.csv layout -> ``domain, signal, level, ame, ci_low, ci_high``.

    fig2.csv interleaves signal headers (``is_header``) with their levels,
    ordered top to bottom by ``y_id``: the signal is forward-filled from each
    header and its domain (signal group) looked up. A table already in the
    long layout is returned as is.
    """
    if "is_header" not in df.columns:
        return df

    domain_of = {s: g for g, signals in SIGNAL_GROUPS.items() for s in signals}
    rows, signal = [], None
    for _, r in df.sort_values("y_id", ascending=False).iterrows():
        if r["is_header"] is True or str(r["is_header"]).strip().upper() == "TRUE":
            signal = r["label_text"]
            continue
        rows.append({"domain": domain_of.get(signal), "signal": signal,
                     "level": r["label_text"], "ame": r["AME"],
                     "ci_low": r["lower"], "ci_high": r["upper"]})
    return pd.DataFrame(rows)


def load_fig3(values_file: str | Path, pvalues_file: str | Path,
              alpha: float = ALPHA, use_bh: bool = False) -> pd.DataFrame:
    """Predicted probabilities per panel, x value and contrast, flagged ``_significant``.

    A contrast is significant when its interaction test (``pvalues_file``,
    read by `bh_table`) has uncorrected p < ``alpha``, or with ``use_bh``
    Benjamini-Hochberg-adjusted p < ``alpha``; tests are matched on panel +
    contrast label, which are unique within a panel. Contrasts without a test
    are flagged non-significant, with a warning. Columns renamed for plotting:
    ``x`` -> ``cultural_index``, ``conf.low/high`` -> ``conf_low/high``, plus
    ``index_name`` (the dimension label).
    """
    values_file = Path(values_file)
    pred = pd.read_csv(values_file)
    unknown = set(pred["panel"]) - set(PANEL_LABELS)
    if unknown:
        raise KeyError(f"{values_file.name} has unknown panels {sorted(unknown)}; "
                       f"expected {list(PANEL_LABELS)}")

    tests = bh_table(pvalues_file, alpha)
    significant = set(tests.loc[tests["sig_bh" if use_bh else "sig_raw"], ["panel", "Contrast"]]
                      .itertuples(index=False, name=None))
    missing = (set(zip(pred["panel"], pred["contrast_label"]))
               - set(zip(tests["panel"], tests["Contrast"])))
    if missing:
        print(f"warning: no p-value for {sorted(missing)}; drawn as non-significant")
    pred["_significant"] = [(panel, contrast) in significant
                            for panel, contrast in zip(pred["panel"], pred["contrast_label"])]

    pred = pred.rename(columns={"x": "cultural_index", "conf.low": "conf_low",
                                "conf.high": "conf_high"})
    pred["index_name"] = pred["panel"].map(PANEL_LABELS)
    return pred


def values_file(values_dir: str | Path, key: str) -> Path:
    """``<values_dir>/si_table_<stem>_predicted_probabilities.csv`` of a dimension."""
    return Path(values_dir) / f"si_table_{CULTURAL_DIMENSIONS[key].values_stem}_predicted_probabilities.csv"


def respondent_sd_points(values_dir: str | Path) -> pd.DataFrame:
    """Respondent mean - 1 SD, mean and mean + 1 SD of each index (rows: dimension
    keys; columns low, mean, high, sd): the index values the SI-table
    probabilities were evaluated at (``moderator_value`` / ``sample_sd``)."""
    rows = {}
    for key in CULTURAL_DIMENSIONS:
        d = pd.read_csv(values_file(values_dir, key))
        at = d.groupby("moderator_level")["moderator_value"].first()
        rows[key] = {col: float(at[level]) for level, col in LEVELS.items()}
        rows[key]["sd"] = float(d["sample_sd"].iloc[0])
    return pd.DataFrame(rows).T


def respondent_index_stats(country_file: str | Path, values_dir: str | Path) -> pd.DataFrame:
    """Respondent mean -/+ 1 SD of each index and where they sit among the countries.

    One row per dimension key: low, mean, high, sd (`respondent_sd_points`);
    N (respondents) and J (countries with a value) from ``country_file``
    (fig3_country_indices.csv); the unweighted country mean / sd / min / max;
    and ``outside_low`` / ``outside_high`` when low / high lie beyond the
    observed countries (an extrapolation).
    """
    countries = pd.read_csv(country_file)
    points = respondent_sd_points(values_dir)
    rows = {}
    for key, dim in CULTURAL_DIMENSIONS.items():
        d = countries.dropna(subset=[dim.index_col])
        x = d[dim.index_col].to_numpy(float)
        p = points.loc[key]
        rows[key] = dict(N=int(d["n_respondents"].sum()), J=len(d),
                         mean=p["mean"], sd=p["sd"], low=p["low"], high=p["high"],
                         country_mean=x.mean(), country_sd=x.std(ddof=1),
                         country_min=x.min(), country_max=x.max(),
                         outside_low=p["low"] < x.min(), outside_high=p["high"] > x.max())
    return pd.DataFrame(rows).T


def respondent_sd_range(values_dir: str | Path) -> dict[str, dict[str, float]]:
    """``{dimension label: {"low", "mean", "high"}}`` (respondent mean -/+ 1 SD)."""
    points = respondent_sd_points(values_dir)
    return {CULTURAL_DIMENSIONS[key].label: {k: float(points.at[key, k]) for k in ("low", "mean", "high")}
            for key in points.index}
