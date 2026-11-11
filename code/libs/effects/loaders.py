"""Read the model estimates behind Figures 2 and 3 and the SI tables.

* `load_fig2`: overall average marginal effects (results/pre/ame/fig2.csv).
* `load_fig3`: predicted probabilities across the cultural dimensions, with a
  significance flag from the p-value table.
* `respondent_index_stats` / `respondent_sd_range`: respondent mean +- 1 SD of
  each cultural index (the Low / Mean / High points of the SI tables).
"""

from pathlib import Path

import pandas as pd

from libs.utils.constants import CULTURAL_DIMENSIONS, FIG2_SIGNAL_ORDER
from libs.utils.stats import weighted_mean_sd

PANEL_LABELS = {d.panel: d.label for d in CULTURAL_DIMENSIONS.values()}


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

    domain_of = {s: g for g, signals in FIG2_SIGNAL_ORDER.items() for s in signals}
    rows, signal = [], None
    for _, r in df.sort_values("y_id", ascending=False).iterrows():
        if r["is_header"] is True or str(r["is_header"]).strip().upper() == "TRUE":
            signal = r["label_text"]
            continue
        rows.append({"domain": domain_of.get(signal), "signal": signal,
                     "level": r["label_text"], "ame": r["AME"],
                     "ci_low": r["lower"], "ci_high": r["upper"]})
    return pd.DataFrame(rows)


def parse_pvalue(value) -> float:
    """p-value from the tables' text ("0.035", "< .001" -> 0.001; else NaN)."""
    s = str(value).strip().lower().lstrip("<>=").strip()
    try:
        return float(s)
    except ValueError:
        return float("nan")


def load_fig3(values_file: str | Path, pvalues_file: str | Path,
              alpha: float = 0.05) -> pd.DataFrame:
    """Predicted probabilities per panel, x value and contrast, flagged ``_significant``.

    A contrast is significant when its p-value (matched on panel + contrast
    label, which are unique within a panel) is below ``alpha``; contrasts
    without a p-value are flagged non-significant, with a warning. Columns
    renamed for plotting: ``x`` -> ``cultural_index``, ``conf.low/high`` ->
    ``conf_low/high``, plus ``index_name`` (the dimension label).
    """
    values_file, pvalues_file = Path(values_file), Path(pvalues_file)
    pred = pd.read_csv(values_file)
    pval = pd.read_csv(pvalues_file)

    unknown = set(pred["panel"]) - set(PANEL_LABELS)
    if unknown:
        raise KeyError(f"{values_file.name} has unknown panels {sorted(unknown)}; "
                       f"expected {list(PANEL_LABELS)}")

    # significant (panel, contrast) pairs
    pval["_p"] = pval["p"].map(parse_pvalue)
    significant = set(pval.loc[pval["_p"] < alpha, ["panel", "Contrast"]]
                      .itertuples(index=False, name=None))
    missing = (set(zip(pred["panel"], pred["contrast_label"]))
               - set(zip(pval["panel"], pval["Contrast"])))
    if missing:
        print(f"warning: no p-value for {sorted(missing)}; drawn as non-significant")
    pred["_significant"] = [(panel, contrast) in significant
                            for panel, contrast in zip(pred["panel"], pred["contrast_label"])]

    pred = pred.rename(columns={"x": "cultural_index", "conf.low": "conf_low",
                                "conf.high": "conf_high"})
    pred["index_name"] = pred["panel"].map(PANEL_LABELS)
    return pred


def respondent_index_stats(country_file: str | Path) -> pd.DataFrame:
    """Respondent mean and SD of each cultural index, one row per dimension key.

    Each country of ``country_file`` (fig3_country_indices.csv) is weighted by
    its ``n_respondents``; countries without a value are dropped. Columns:
    N, J (countries), mean, sd, low (mean - sd), high (mean + sd), the
    unweighted country mean / sd / min / max, and ``outside_low`` /
    ``outside_high`` when low / high lie beyond the observed countries.
    """
    countries = pd.read_csv(country_file)
    rows = {}
    for key, dim in CULTURAL_DIMENSIONS.items():
        d = countries.dropna(subset=[dim.index_col])
        x, w = d[dim.index_col].to_numpy(float), d["n_respondents"].to_numpy(float)
        mean, sd = weighted_mean_sd(x, w)
        rows[key] = dict(N=int(w.sum()), J=len(d), mean=mean, sd=sd,
                         low=mean - sd, high=mean + sd,
                         country_mean=x.mean(), country_sd=x.std(ddof=1),
                         country_min=x.min(), country_max=x.max(),
                         outside_low=(mean - sd) < x.min(),
                         outside_high=(mean + sd) > x.max())
    return pd.DataFrame(rows).T


def respondent_sd_range(country_file: str | Path) -> dict[str, dict[str, float]]:
    """``{dimension label: {"low", "mean", "high"}}`` (respondent mean +- 1 SD)."""
    stats = respondent_index_stats(country_file)
    return {CULTURAL_DIMENSIONS[key].label: {k: float(stats.at[key, k]) for k in ("low", "mean", "high")}
            for key in stats.index}

