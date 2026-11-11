"""libs.utils.stats"""

import math

import numpy as np
import pandas as pd
import pytest

from libs.utils import stats


def test_weighted_mean_sd_matches_repeated_values():
    mean, sd = stats.weighted_mean_sd([1.0, 3.0], [1, 3])
    expanded = np.array([1.0, 3.0, 3.0, 3.0])
    assert mean == pytest.approx(expanded.mean())
    assert sd == pytest.approx(expanded.std(ddof=1))


def test_weighted_quantile():
    counts = pd.Series([1, 2, 1], index=[20, 30, 40])
    assert stats.weighted_quantile(counts, 0.5) == 30
    assert stats.weighted_quantile(counts, 0.0) == 20
    assert stats.weighted_quantile(counts, 1.0) == 40


def test_wilson_ci():
    lo, hi = stats.wilson_ci(8, 10)
    assert lo < 0.8 < hi
    assert (lo, hi) == pytest.approx((0.4902, 0.9433), abs=1e-4)
    assert all(math.isnan(v) for v in stats.wilson_ci(0, 0))


def test_p_from_z():
    assert stats.p_from_z(1.959964) == pytest.approx(0.05, abs=1e-6)
    assert stats.p_from_z(-1.959964) == pytest.approx(0.05, abs=1e-6)


def test_benjamini_hochberg():
    # reference values from statsmodels.multipletests(method="fdr_bh")
    p = [0.01, 0.04, 0.03, 0.005]
    assert stats.benjamini_hochberg(p) == pytest.approx([0.02, 0.04, 0.04, 0.02])
    assert (stats.benjamini_hochberg([0.9, 0.95]) <= 1).all()


def test_cohen_kappa():
    perfect = pd.DataFrame([[5, 0], [0, 5]], index=["a", "b"], columns=["a", "b"])
    assert stats.cohen_kappa(perfect) == pytest.approx(1.0)
    chance = pd.DataFrame([[25, 25], [25, 25]], index=["a", "b"], columns=["a", "b"])
    assert stats.cohen_kappa(chance) == pytest.approx(0.0)


def test_divergence():
    p = pd.Series([1.0, 0.0], index=["a", "b"])
    q = pd.Series([0.0, 1.0], index=["a", "b"])
    assert stats.divergence(p, q) == pytest.approx((1.0, 1.0))
    assert stats.divergence(p, p) == pytest.approx((0.0, 0.0))


def test_classification_metrics():
    truth = pd.Series(["a", "a", "b", "b"])
    pred = pd.Series(["a", "b", "b", "b"])
    m = stats.classification_metrics(truth, pred).set_index("class")
    assert m.at["a", "precision"] == 1.0 and m.at["a", "recall"] == 0.5
    assert m.at["b", "precision"] == pytest.approx(2 / 3) and m.at["b", "recall"] == 1.0
    assert m.at["accuracy", "f1"] == 0.75
    assert list(m.index[-3:]) == ["macro avg", "weighted avg", "accuracy"]


def test_shannon_index():
    assert stats.shannon_index(["a", "a"]) == 0.0
    assert stats.shannon_index(["a", "b"]) == pytest.approx(1.0)
    assert stats.shannon_index(["a", "b"], norm=False) == pytest.approx(math.log(2))
