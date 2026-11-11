"""libs.visuals: every figure builds on synthetic data (smoke tests)."""

import matplotlib.pyplot as plt
import pandas as pd
import pytest

import synthetic
from libs.effects import loaders, multiple_testing
from libs.effects.contrasts import line_order
from libs.utils.ios import output_stem, save_figure
from libs.visuals import ame_forest_plot, predprob_culture, survey, validation
from libs.visuals.multiple_testing import plot_pvalue_grid
from libs.visuals.style import tint


@pytest.fixture
def fig3(tmp_path):
    values, pvalues = synthetic.fig3_tables()
    values.to_csv(tmp_path / "values.csv", index=False)
    pvalues.to_csv(tmp_path / "pvalues.csv", index=False)
    synthetic.country_indices().to_csv(tmp_path / "countries.csv", index=False)
    return tmp_path


def _texts(fig):
    return {t.get_text() for t in fig.findobj(plt.Text)}


def test_tint():
    assert tint("#000000", 0.0) == (1.0, 1.0, 1.0)
    assert tint("#ff0000", 1.0) == (1.0, 0.0, 0.0)


def test_save_figure(tmp_path):
    fig, _ = plt.subplots()
    stem = output_stem(tmp_path / "sub", "fig", version="3")
    paths = save_figure(fig, stem, ["pdf", ".png"])
    assert [p.name for p in paths] == ["fig_v3.pdf", "fig_v3.png"] and all(p.exists() for p in paths)


def test_figure2():
    fig, ax = ame_forest_plot.plot_ame_forest(synthetic.fig2_table(), group_legend=True)
    assert "Rich-get-richer" in _texts(fig)            # display label of the signal
    assert len(ax.get_yticks()) == 12
    plt.close(fig)


@pytest.mark.parametrize("style", predprob_culture.X_REFERENCE_STYLES)
def test_figure3(fig3, style):
    df = loaders.load_fig3(fig3 / "values.csv", fig3 / "pvalues.csv")
    ref = loaders.respondent_sd_range(fig3 / "countries.csv")
    fig = predprob_culture.plot_figure3(df, values_to_show="all", bipolar=True,
                                        show_culture_colors=True, show_random=True,
                                        x_reference=ref, sd_range_style=style)
    texts = _texts(fig)
    assert {"a) Universalism", "d) Traditionalism", "R1+", "A3−−"} <= texts
    plt.close(fig)


def test_figure3_positive_only(fig3):
    df = loaders.load_fig3(fig3 / "values.csv", fig3 / "pvalues.csv")
    fig = predprob_culture.plot_figure3(df, level_labels=True)
    assert any("(referred)" in t for t in _texts(fig))
    plt.close(fig)


def test_plot_ame_rejects_bad_options(fig3):
    df = loaders.load_fig3(fig3 / "values.csv", fig3 / "pvalues.csv")
    with pytest.raises(ValueError):
        predprob_culture.plot_ame(df, values_to_show="some")
    with pytest.raises(ValueError):    # strip needs the culture colors
        predprob_culture.plot_ame(df, x_reference={"Universalism": {"low": 0, "mean": 1, "high": 2}},
                                  x_reference_style="strip")


def test_pvalue_grid(fig3):
    df = multiple_testing.bh_table(fig3 / "pvalues.csv")
    fig = plot_pvalue_grid(df, line_order(), list(loaders.PANEL_LABELS.values()))
    assert "R1+" in {t.get_text() for t in fig.axes[0].get_yticklabels()}
    plt.close(fig)


def test_survey_figures():
    pct = pd.DataFrame({"Very negative impact": [10, 20], "Neutral impact": [50, 50],
                        "Very positive impact": [30, 25], "Do not know": [10, 5]},
                       index=["item a", "item b"])
    figs = [survey.stacked_hbar(pct, title="t"),
            survey.bars(pct.iloc[0], diverging=True),
            survey.grouped_bars(pct.T, note="note", hatches={}, rotated_fontsize=9)]
    mob = pd.DataFrame({"country": list("ABCD"), "born_n": [5, 6, 7, 8], "resident_n": [5, 6, 7, 8],
                        "left_country_of_birth": [1, 2, 0, 4], "arrived_from_abroad": [3, 0, 2, 1]})
    mob["net"] = mob["arrived_from_abroad"] - mob["left_country_of_birth"]
    figs += [survey.mobility_bars(mob, top=3, others=True, annotate={"A"}),
             survey.mobility_butterfly(mob, top=3, others=True)]
    for fig in figs:
        assert isinstance(fig, plt.Figure)
        plt.close(fig)


def test_validation_figures():
    summary = pd.DataFrame([{"question": q, "sample": s, "n": 100, "accuracy": 0.9, "CI low": 0.85,
                             "CI high": 0.95, "baseline": 0.6, "kappa": 0.8}
                            for q in validation.QUESTIONS for s in ("all", "unique")])
    confusion = pd.DataFrame([[8, 2], [1, 9]], index=["Female", "Male"], columns=["Female", "Male"])
    pc = pd.DataFrame({"precision": [0.9, 0.8], "recall": [0.85, 0.95], "support": [30, 40]},
                      index=["X", "Y"])
    shares = {q: pd.DataFrame({"reported": [0.6, 0.4], "inferred": [0.5, 0.5],
                               "difference (pp)": [-10.0, 10.0]}, index=["a", "b"])
              for q in validation.QUESTIONS}
    figs = [validation.plot_accuracy(summary, ["all", "unique"], "unique"),
            validation.plot_confusions(confusion, confusion),
            validation.plot_country_precision_recall(pc),
            validation.plot_share_differences(shares)]
    assert validation.difference_limit(shares) == 12
    for fig in figs:
        plt.close(fig)
