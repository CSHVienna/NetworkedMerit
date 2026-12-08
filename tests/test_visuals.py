"""libs.visuals: every figure builds on synthetic data (smoke tests)."""

import matplotlib.pyplot as plt
import pandas as pd
import pytest

import synthetic
from libs.effects import loaders, moderation, multiple_testing
from libs.utils.constants import CONTRAST_DISPLAY_LABELS, CONTRAST_ORDER
from libs.utils.ios import output_stem, save_figure
from libs.visuals import ame_forest_plot, predprob_culture, survey, validation
from libs.visuals.multiple_testing import plot_figure3_summary, plot_pvalue_grid
from libs.visuals.style import center_arrows, plain_text, tint


def _texts(fig):
    return {plain_text(t) for t in fig.findobj(plt.Text)}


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


def test_figure2_signal_ids():
    df = synthetic.fig2_table()
    fig, _ = ame_forest_plot.plot_ame_forest(df, signal_ids=True)
    assert {"R1: Broker advantage", "A1: Rich-get-richer"} <= _texts(fig)
    plt.close(fig)
    fig, _ = ame_forest_plot.plot_ame_forest(df)
    assert "Broker advantage" in _texts(fig) and "R1: Broker advantage" not in _texts(fig)
    plt.close(fig)


def test_figure2_follows_figure3_order():
    """Rows in Figure 3 legend order (`CONTRAST_ORDER`), whatever the input order."""
    df = loaders.normalize_fig2(synthetic.fig2_table()).iloc[::-1]
    fig, ax = ame_forest_plot.plot_ame_forest(df)
    shown = [t.get_text() for t in ax.get_yticklabels()]
    expected = [CONTRAST_DISPLAY_LABELS.get(c, c) for c in CONTRAST_ORDER if c in set(df["level"])]
    assert shown == expected
    plt.close(fig)


@pytest.mark.parametrize("style", predprob_culture.X_REFERENCE_STYLES)
def test_figure3(fig3_files, style):
    df = loaders.load_fig3(fig3_files / "values.csv", fig3_files / "pvalues.csv")
    ref = loaders.respondent_sd_range(fig3_files)
    fig = predprob_culture.plot_figure3(df, x_reference=ref, sd_range_style=style)   # paper defaults
    texts = _texts(fig)
    assert {"a) Universalism", "d) Traditionalism", "R1+", "A3−−"} <= texts
    plt.close(fig)


def test_figure3_positive_only(fig3_files):
    df = loaders.load_fig3(fig3_files / "values.csv", fig3_files / "pvalues.csv")
    fig = predprob_culture.plot_figure3(df, values_to_show="positive", level_labels=True)
    assert any("(referred)" in t for t in _texts(fig))
    plt.close(fig)


def test_figure3_rejects_bad_options(fig3_files):
    df = loaders.load_fig3(fig3_files / "values.csv", fig3_files / "pvalues.csv")
    with pytest.raises(ValueError):
        predprob_culture.plot_figure3(df, values_to_show="some")
    with pytest.raises(ValueError):    # strip needs the culture colors
        predprob_culture.plot_figure3(df, show_culture_colors=False, sd_range_style="strip",
                                      x_reference={"Universalism": {"low": 0, "mean": 1, "high": 2}})


def test_pvalue_grid(fig3_files):
    df = multiple_testing.bh_table(fig3_files / "pvalues.csv")
    fig = plot_pvalue_grid(df)
    assert {"Relational signals", "R1: Broker advantage", "Referred by someone trusted   R1+",
            "low → high power distance"} <= _texts(fig)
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


@pytest.mark.parametrize("use_bh", [False, True])
def test_moderation_summary_figure(fig3_files, use_bh):
    bh = multiple_testing.bh_table(fig3_files / "pvalues.csv")
    df = moderation.moderation_summary(moderation.change_at_sd(fig3_files), bh, use_bh=use_bh)
    fig = plot_figure3_summary(df, moderation.RANGE_LABELS["sd"], use_bh=use_bh)
    texts = _texts(fig)
    assert {"Relational signals", "R1: Broker advantage", "▲ +2.0"} <= texts
    assert "Referred by someone trusted   R1+" in texts
    plt.close(fig)


def test_minus():
    from libs.visuals.style import minus
    assert minus("R1-") == "R1−" and minus("-3.4 → 0.2") == "−3.4 → 0.2"


@pytest.mark.parametrize("backend", ["agg", "pdf"])
def test_center_arrows_keeps_plain_layout(backend):
    """Only the drawn arrow changes: the box (layout, saved bounding box) is
    the plain text's, in raster and vector output."""
    from matplotlib.backends.backend_pdf import PdfFile, RendererPdf
    import io
    fig = plt.figure()
    plain = fig.text(0.1, 0.5, "secular → traditional", va="top")
    centered = fig.text(0.1, 0.5, "secular → traditional", va="top")
    center_arrows(centered)
    if backend == "agg":
        renderer = fig.canvas.get_renderer()
    else:
        renderer = RendererPdf(PdfFile(io.BytesIO()), fig.dpi, *fig.get_size_inches())
    assert plain_text(centered) == "secular → traditional" != centered.get_text()
    assert (centered.get_window_extent(renderer).bounds
            == plain.get_window_extent(renderer).bounds)
    plt.close(fig)
