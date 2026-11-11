"""Small synthetic versions of the project's input tables, for the tests."""

import numpy as np
import pandas as pd

from libs.utils.constants import (CULTURAL_DIMENSIONS, FIG2_SIGNAL_ORDER, PREDICTOR_SIGNALS,
                                  SIGNAL_CONTRASTS, SIGNAL_GROUPS)

SIGNAL_PREDICTORS = {s: p for p, s in PREDICTOR_SIGNALS.items()}


def fig2_table() -> pd.DataFrame:
    """fig2.csv layout: a header row per signal, then its levels, by y_id (top = highest)."""
    rows = []
    for signals in FIG2_SIGNAL_ORDER.values():
        for signal in signals:
            rows.append(dict(label_text=signal, AME=np.nan, lower=np.nan, upper=np.nan,
                             is_header="TRUE"))
            for k, level in enumerate(SIGNAL_CONTRASTS[signal][:-1]):
                ame = 0.05 * (k + 1) * (-1) ** k
                rows.append(dict(label_text=level, AME=ame, lower=ame - 0.02,
                                 upper=ame + 0.02, is_header="FALSE"))
    df = pd.DataFrame(rows)
    df["y_id"] = np.arange(len(df))[::-1]
    return df


def fig3_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(values, p-values) in the layout of fig3_values_all_panels.csv and
    fig3_pvalues_all_panels.csv; every other contrast is significant."""
    values, pvalues = [], []
    xs = np.linspace(-2, 2, 5)
    for d in CULTURAL_DIMENSIONS.values():
        i = 0
        for signals in SIGNAL_GROUPS.values():
            for signal in signals:
                for contrast in SIGNAL_CONTRASTS[signal]:
                    for x in xs:
                        est = 0.5 + 0.02 * i * x / 10
                        values.append(dict(panel=d.panel, x=x, estimate=est, **{
                            "conf.low": est - 0.03, "conf.high": est + 0.03},
                            facet_label=signal, contrast_label=contrast,
                            x_axis=f"{d.label} (z; higher = more)"))
                    z = 3.0 if i % 2 == 0 else 0.5
                    pvalues.append(dict(panel=d.panel, Predictor=SIGNAL_PREDICTORS[signal],
                                        Contrast=contrast, Estimate=0.1, **{"Robust SE": 0.1 / z},
                                        z=z, p="< .001" if z > 2 else "0.617"))
                    i += 1
    return pd.DataFrame(values), pd.DataFrame(pvalues)


def country_indices() -> pd.DataFrame:
    """fig3_country_indices.csv layout: index values and respondents per country."""
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"country_name": [f"C{i}" for i in range(12)],
                       "n_respondents": rng.integers(1, 100, 12)})
    for d in CULTURAL_DIMENSIONS.values():
        df[d.index_col] = rng.normal(size=12)
    df.loc[0, CULTURAL_DIMENSIONS["collectivism"].index_col] = np.nan
    return df


def predprob_values() -> pd.DataFrame:
    """<dimension>_predicted_probabilities.csv layout (values kept as text)."""
    rows, order = [], 0
    for group, signals in SIGNAL_GROUPS.items():
        for signal in signals:
            for contrast in SIGNAL_CONTRASTS[signal]:
                order += 1
                rows.append(dict(group=group, mechanism=signal, contrast=contrast,
                                 row_order=str(order), low="0.500", low_se="0.010",
                                 mean="0.510", mean_se="0.011", high="0.520", high_se="0.012"))
    return pd.DataFrame(rows)
