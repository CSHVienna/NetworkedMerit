"""Small synthetic versions of the project's input tables, for the tests."""

import numpy as np
import pandas as pd

from libs.utils.constants import (CULTURAL_DIMENSIONS, PREDICTOR_SIGNALS,
                                  SIGNAL_CONTRASTS, SIGNAL_GROUPS)

SIGNAL_PREDICTORS = {s: p for p, s in PREDICTOR_SIGNALS.items()}


def fig2_table() -> pd.DataFrame:
    """fig2.csv layout: a header row per signal, then its levels, by y_id (top = highest)."""
    rows = []
    for signals in SIGNAL_GROUPS.values():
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
    fig3_pvalues_all_panels.csv; every other contrast is significant.

    Half of the 80 tests have z = 3 (p = .0027) and half z = 0.5 (p = .617),
    so BH over all 80 gives q = .0027 * 80 / 40 = .0054 and q = .617.
    """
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
                    z, p, q = (3.0, 0.0027, 0.0054) if i % 2 == 0 else (0.5, 0.617, 0.617)
                    pvalues.append(dict(panel=d.panel, Predictor=SIGNAL_PREDICTORS[signal],
                                        Contrast=contrast, Estimate=0.1, **{"Robust SE": 0.1 / z},
                                        z=z, p=f"{p:.3f}", p_value=p, q_value=q))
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
                rows.append(dict(group=group, signal=signal, contrast=contrast,
                                 row_order=str(order), low="0.500", low_se="0.010",
                                 mean="0.510", mean_se="0.011", high="0.520", high_se="0.012"))
    return pd.DataFrame(rows)


def write_predprob_mean_sd(folder) -> None:
    """si_table_<stem>_predicted_probabilities.csv of every dimension, as in
    results/pre/predicted_probabilities_mean_sd/: each line rises by 0.01 from
    Low to Mean to High (index -1, 0, 1)."""
    from libs.effects.loaders import values_file
    for key in CULTURAL_DIMENSIONS:
        rows = [dict(dimension=key, mechanism=signal, contrast=contrast, moderator_level=level,
                     moderator_value=k - 1.0, sample_sd=1.0,
                     estimate=0.5 + 0.01 * k, **{"std.error": 0.01})
                for signal, contrasts in SIGNAL_CONTRASTS.items() for contrast in contrasts
                for k, level in enumerate(("Low", "Mean", "High"))]
        pd.DataFrame(rows).to_csv(values_file(folder, key), index=False)
