"""Small statistics used across the project (no plotting, no file IO)."""

import math
from collections import Counter

import numpy as np
import pandas as pd


def weighted_mean_sd(x, w) -> tuple[float, float]:
    """Weighted mean and SD of ``x`` with frequency weights ``w`` (SD with N - 1).

    Used for the respondent mean +- 1 SD of a country-level index, each country
    weighted by its number of respondents.
    """
    x, w = np.asarray(x, float), np.asarray(w, float)
    mean = np.average(x, weights=w)
    sd = np.sqrt(np.sum(w * (x - mean) ** 2) / (w.sum() - 1))
    return mean, sd


def weighted_quantile(counts: pd.Series, q: float):
    """Value at quantile ``q`` of a distribution given as ``{value: count}``
    (index sorted ascending)."""
    cum = counts.cumsum().to_numpy()
    return counts.index[np.searchsorted(cum, q * cum[-1])]


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval of the proportion ``k / n`` (NaNs when n = 0)."""
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (centre - half, centre + half)


def p_from_z(z: float) -> float:
    """Two-sided p-value of a standard-normal statistic: 2 * Phi(-|z|)."""
    return math.erfc(abs(z) / math.sqrt(2))


def benjamini_hochberg(p) -> np.ndarray:
    """BH-adjusted p-values (same as statsmodels ``multipletests(method='fdr_bh')``)."""
    p = np.asarray(p, float)
    n = len(p)
    order = np.argsort(p)
    adjusted = p[order] * n / np.arange(1, n + 1)
    adjusted = np.minimum.accumulate(adjusted[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(adjusted, 1)
    return out


def cohen_kappa(confusion: pd.DataFrame) -> float:
    """Cohen's kappa of a confusion table (rows: truth, columns: prediction)."""
    n = confusion.to_numpy().sum()
    shared = [k for k in confusion.index if k in confusion.columns]
    observed = sum(confusion.at[k, k] for k in shared) / n
    expected = sum(confusion.loc[k].sum() * confusion[k].sum() for k in shared) / n ** 2
    return (observed - expected) / (1 - expected)


def divergence(p: pd.Series, q: pd.Series) -> tuple[float, float]:
    """Jensen-Shannon divergence (bits; 0 identical, 1 disjoint) and total
    variation distance between two distributions over the same categories.

    Plain KL is unusable here: some categories exist on one side only.
    """
    p, q = p / p.sum(), q / q.sum()
    m = (p + q) / 2

    def kl(a, b):
        mask = a > 0
        return float((a[mask] * np.log2(a[mask] / b[mask])).sum())

    return 0.5 * kl(p, m) + 0.5 * kl(q, m), 0.5 * float((p - q).abs().sum())


def classification_metrics(truth: pd.Series, pred: pd.Series) -> pd.DataFrame:
    """Per-class precision, recall, F1 and support, plus macro / weighted
    averages and accuracy (as rows ``"macro avg"``, ``"weighted avg"``,
    ``"accuracy"``)."""
    classes = sorted(set(truth.unique()) | set(pred.unique()))
    rows = []
    for c in classes:
        tp = ((truth == c) & (pred == c)).sum()
        fp = ((truth != c) & (pred == c)).sum()
        fn = ((truth == c) & (pred != c)).sum()
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        rows.append({"class": c, "support": int((truth == c).sum()),
                     "precision": precision, "recall": recall, "f1": f1})
    m = pd.DataFrame(rows)

    # summary rows
    n = len(truth)
    accuracy = (truth == pred).mean()
    m.loc[len(m)] = {"class": "macro avg", "support": n,
                     "precision": m.precision.mean(), "recall": m.recall.mean(),
                     "f1": m.f1.mean()}
    w = m.iloc[:-1]["support"] / n
    m.loc[len(m)] = {"class": "weighted avg", "support": n,
                     "precision": (m.iloc[:-1].precision * w).sum(),
                     "recall": (m.iloc[:-1].recall * w).sum(),
                     "f1": (m.iloc[:-1].f1 * w).sum()}
    m.loc[len(m)] = {"class": "accuracy", "support": n,
                     "precision": accuracy, "recall": accuracy, "f1": accuracy}
    return m


def shannon_index(items, norm: bool = True) -> float:
    """Shannon diversity of a list of categories; ``norm`` divides by log(S)
    (0 = one category, 1 = all equally frequent)."""
    counts = Counter(items)
    n = sum(counts.values())
    ps = [c / n for c in counts.values()]
    h = -sum(p * math.log(p) for p in ps if p > 0)
    if not norm:
        return h
    return h / math.log(len(ps)) if len(ps) > 1 else 0.0
