"""
Cultural value scores per country (results/pre/cultural_indices/country_<name>.csv).

Each file has one row per country with its raw score(s) and the z-score used
in the models (`CulturalDimension.value_col`); that z-score is loaded as
`value`. Each entry in CULTURAL_VALUES describes the two poles of the scale
(low → high) and the value range used to center the color scale.
"""

from pathlib import Path

import pandas as pd

from libs.utils.constants import CULTURAL_DIMENSIONS
from libs.utils.paths import CULTURAL_INDICES_DIR

from .normalize import resolve, short_name

DEFAULT_DATA_DIR = CULTURAL_INDICES_DIR

# name → scale metadata. vmid is the value that gets the neutral color; vmin/vmax are the
# values that get the end colors (None = the countries' min/max, each side stretched
# independently around vmid). All values are z-scores, so the neutral color sits at 0.
CULTURAL_VALUES: dict[str, dict] = {
    "universalism": dict(
        title="Universalism index (z-score)", label="Universalism",
        low_label="Particularistic", low_desc="Personal relationships,<br>unique circumstances",
        high_label="Universalistic", high_desc="Formal rules, equal<br>treatment for everyone",
        vmid=0.0, vmin=None, vmax=None,
    ),
    "collectivism": dict(
        title="Collectivism (z-score)", label="Collectivism",
        low_label="Individualistic", low_desc="Personal autonomy, self-<br>reliance",
        high_label="Collectivistic", high_desc="Group loyalty,<br>interdependence",
        vmid=0.0, vmin=None, vmax=None,
    ),
    "power_distance": dict(
        title="Power distance (z-score)", label="Power distance",
        low_label="Egalitarian", low_desc="Flat hierarchies,<br>shared authority",
        high_label="Hierarchical", high_desc="Accepted inequality,<br>deference to authority",
        vmid=0.0, vmin=None, vmax=None,
    ),
    "traditionalism": dict(
        title="Traditionalism index (z-score)", label="Traditionalism",
        low_label="Secular", low_desc="Rational authority, less<br>weight on religion",
        high_label="Traditional", high_desc="Religion, family, national<br>pride",
        vmid=0.0, vmin=None, vmax=None,
    ),
}


def load_cultural_values(name: str, data_dir: str | Path = DEFAULT_DATA_DIR, zscore: bool = False) -> pd.DataFrame:
    """Load <data_dir>/country_<name>.csv and add ISO3 country_code.

    Columns: country, country_code, value (the model z-score), n_respondents.
    zscore=True re-standardizes value across the listed countries (mean 0, std 1).
    """
    df = pd.read_csv(Path(data_dir) / f"country_{name}.csv")
    df = df.rename(columns={CULTURAL_DIMENSIONS[name].value_col: "value"})
    if zscore:
        df["value"] = (df["value"] - df["value"].mean()) / df["value"].std()
    df["country_code"] = [resolve(c).country_code for c in df["country"]]
    df["country"] = df["country"].map(short_name)  # e.g. "Viet Nam" -> "Vietnam"
    return df[["country", "country_code", "value", "n_respondents"]]


def cultural_values_long(names: list[str] | None = None,
                         data_dir: str | Path = DEFAULT_DATA_DIR) -> pd.DataFrame:
    """All dimensions stacked (`load_cultural_values` columns + ``cultural_dimension``)."""
    names = list(CULTURAL_VALUES) if names is None else names
    frames = [load_cultural_values(n, data_dir).assign(cultural_dimension=n) for n in names]
    return pd.concat(frames, ignore_index=True)


def coverage_summary(values: pd.DataFrame, few: int = 10) -> pd.DataFrame:
    """Per dimension: countries with / without a value, and whether a country's
    value depends on its number of respondents (Spearman rho; Mann-Whitney of
    countries with fewer than ``few`` respondents vs the rest; respondent-weighted
    vs country mean), rounded to 3 decimals as reported."""
    import numpy as np
    from scipy.stats import mannwhitneyu, spearmanr

    rows = []
    for dim, g in values.groupby("cultural_dimension"):
        missing = g[g["value"].isna()]
        g = g.dropna(subset=["value"])
        rho, p = spearmanr(g["value"], g["n_respondents"])
        low = g["n_respondents"] < few
        _, p_mw = mannwhitneyu(g.loc[low, "value"], g.loc[~low, "value"])
        rows.append(dict(
            dim=dim, n_countries=len(g), rho_value_vs_n=rho, p=p,
            median_low_n=g.loc[low, "value"].median(),
            median_high_n=g.loc[~low, "value"].median(), p_mw=p_mw,
            country_mean=g["value"].mean(),
            respondent_weighted_mean=np.average(g["value"], weights=g["n_respondents"]),
            n_countries_missing_value=len(missing),
            n_resp_missing_value=missing["n_respondents"].sum(),
            n_resp_with_value=g["n_respondents"].sum(),
        ))
    return pd.DataFrame(rows).set_index("dim").round(3)


def coverage_latex(summary: pd.DataFrame, order: list[str]) -> str:
    """SI table of `coverage_summary`: countries and respondents with / without
    a value, rho with stars, and weighted minus country mean."""
    def num(x, sign=False):
        return f"${x:+.2f}$" if sign else f"${x:.2f}$"

    def stars(p):
        return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""

    rows = []
    for dim, r in zip(order, summary.loc[order].to_dict("records")):   # keeps ints as ints
        rows.append(" & ".join([
            dim.replace("_", " ").capitalize(),
            f"{r['n_countries']} / {r['n_countries_missing_value']}",
            f"{r['n_resp_with_value']:,} / {r['n_resp_missing_value']:,}",
            num(r["rho_value_vs_n"], sign=True) + f"$^{{{stars(r['p'])}}}$",
            num(r["respondent_weighted_mean"] - r["country_mean"], sign=True),
        ]) + r" \\")
    return "\n".join([
        r"\begin{tabular}{lccrr}", r"\toprule",
        r" & Countries & Respondents & & Weighted $-$ \\",
        r"Dimension & with / wo value & with / wo value & $\rho$ & country mean \\",
        r"\midrule", *rows, r"\bottomrule", r"\end{tabular}",
    ])
