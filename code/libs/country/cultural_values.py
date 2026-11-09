"""
Cultural value scores per country (results/cultural_indices/country_<name>.csv).

Each file has one row per country with its raw score(s) and the z-score used
in the models (column VALUE_COLUMNS[name]); that z-score is loaded as `value`.
Each entry in CULTURAL_VALUES describes the two poles of the scale (low → high)
and the value range used to center the color scale.
"""

from pathlib import Path

import pandas as pd

from .normalize import resolve, short_name

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[3] / "results" / "cultural_indices"

# name → column of country_<name>.csv holding the (model) z-score
VALUE_COLUMNS: dict[str, str] = {
    "universalism": "universalism_index_z_model",
    "collectivism": "collectivism_z_model",
    "power_distance": "power_distance_z_model",
    "traditionalism": "traditionalism_index_z_model (higher = more traditional)",
}

# name → scale metadata. vmid is the neutral midpoint; vmin/vmax fix the range (None = symmetric around vmid, or data range if vmid is None).
# All values are z-scores, so every scale is centered at 0.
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

    Columns: country, country_code, value (the model z-score, VALUE_COLUMNS[name]), n_respondents.
    zscore=True re-standardizes value across the listed countries (mean 0, std 1).
    """
    df = pd.read_csv(Path(data_dir) / f"country_{name}.csv")
    df = df.rename(columns={VALUE_COLUMNS[name]: "value"})
    if zscore:
        df["value"] = (df["value"] - df["value"].mean()) / df["value"].std()
    df["country_code"] = [resolve(c).country_code for c in df["country"]]
    df["country"] = df["country"].map(short_name)  # e.g. "Viet Nam" -> "Vietnam"
    return df[["country", "country_code", "value", "n_respondents"]]


def cultural_values_table(names: list[str] | None = None, *, zscore: bool = False,
                          data_dir: str | Path = DEFAULT_DATA_DIR) -> pd.DataFrame:
    """Wide table: one row per country, one column per dimension (CULTURAL_VALUES label); NaN = no data.

    zscore=True standardizes each dimension separately (mean 0, std 1 within that dimension).
    """
    names = list(CULTURAL_VALUES) if names is None else names
    cols = {CULTURAL_VALUES[n]["label"]: load_cultural_values(n, data_dir, zscore).set_index("country")["value"]
            for n in names}
    return pd.DataFrame(cols).rename_axis("country")
