"""libs.effects: loaders, multiple testing and the SI LaTeX tables"""

import numpy as np
import pandas as pd
import pytest

import synthetic
from libs.effects import loaders, multiple_testing
from libs.effects import predprob_tables as pt
from libs.utils.constants import CULTURAL_DIMENSIONS


@pytest.fixture
def fig3_files(tmp_path):
    values, pvalues = synthetic.fig3_tables()
    values.to_csv(tmp_path / "values.csv", index=False)
    pvalues.to_csv(tmp_path / "pvalues.csv", index=False)
    synthetic.country_indices().to_csv(tmp_path / "countries.csv", index=False)
    return tmp_path


def test_load_fig2(tmp_path):
    synthetic.fig2_table().to_csv(tmp_path / "fig2.csv", index=False)
    df = loaders.load_fig2(tmp_path / "fig2.csv")
    assert list(df.columns) == ["domain", "signal", "level", "ame", "ci_low", "ci_high"]
    assert df["domain"].notna().all()
    assert df.iloc[0]["signal"] == "Broker advantages"
    # a table already in the long layout is returned as is
    assert loaders.normalize_fig2(df) is df


@pytest.mark.parametrize("text, value", [("0.035", 0.035), ("< .001", 0.001), ("<.05", 0.05)])
def test_parse_pvalue(text, value):
    assert loaders.parse_pvalue(text) == value
    assert np.isnan(loaders.parse_pvalue("n/a"))


def test_load_fig3(fig3_files):
    df = loaders.load_fig3(fig3_files / "values.csv", fig3_files / "pvalues.csv")
    assert {"cultural_index", "conf_low", "conf_high", "index_name", "_significant"} <= set(df)
    assert set(df["index_name"]) == {d.label for d in CULTURAL_DIMENSIONS.values()}
    assert 0 < df["_significant"].mean() < 1


def test_load_fig3_unknown_panel(fig3_files):
    values = pd.read_csv(fig3_files / "values.csv").assign(panel="z_unknown")
    values.to_csv(fig3_files / "values.csv", index=False)
    with pytest.raises(KeyError):
        loaders.load_fig3(fig3_files / "values.csv", fig3_files / "pvalues.csv")


def test_respondent_stats(fig3_files):
    stats = loaders.respondent_index_stats(fig3_files / "countries.csv")
    assert list(stats.index) == list(CULTURAL_DIMENSIONS)
    assert stats.at["collectivism", "J"] == 11          # one country without a value
    st = stats.loc["universalism"]
    assert st["low"] == pytest.approx(st["mean"] - st["sd"])
    ranges = loaders.respondent_sd_range(fig3_files / "countries.csv")
    assert ranges["Universalism"]["mean"] == pytest.approx(st["mean"])


def test_bh_table(fig3_files):
    df = multiple_testing.bh_table(fig3_files / "pvalues.csv")
    assert len(df) == 80 and set(df["status"]) <= set(multiple_testing.STATUSES)
    assert (df["p_bh"] >= df["p"] - 1e-12).all()
    summary = multiple_testing.bh_summary(df)
    assert summary.loc["Total", "tests"] == 80


def test_predprob_tables(fig3_files):
    st = loaders.respondent_index_stats(fig3_files / "countries.csv").loc["universalism"]
    tbl = synthetic.predprob_values()
    tbl["row_order"] = tbl["row_order"].astype(int)

    original = pt.make_table("universalism", st, tbl)
    assert original.startswith(r"\begin{table}[!h]") and r"\multirow" in original
    assert pt.TABLE_SPECS["universalism"].label in original

    compact = pt.make_table_compact("universalism", st, tbl)
    assert r"0.500\,{\fontsize{6}{7}\selectfont(0.010)}" in compact
    assert r"\definecolor" not in compact

    fig3 = pt.make_table_compact("universalism", st, tbl, pt.FIG3_STYLE)
    assert r"\definecolor{grpR}{HTML}{1267B3}" in fig3 and "R1\\; Broker advantages" in fig3

    grey_style = pt.CompactStyle(figure3_order=True, grey_nonsignificant=True)
    grey = pt.make_table_compact("universalism", st, tbl, grey_style,
                                 lambda contrast: contrast != "Same gender")
    assert r"\textcolor{gray}{Same gender}" in grey and "Rows in grey" in grey


def test_significance_lookup(fig3_files):
    bh = multiple_testing.bh_table(fig3_files / "pvalues.csv")
    bh[multiple_testing.OUTPUT_COLUMNS].to_csv(fig3_files / "bh.csv", index=False)
    is_sig = pt.significance_lookup(fig3_files / "bh.csv")
    assert is_sig("universalism", "Referred by someone trusted")
    assert not is_sig("universalism", "Not referred by someone trusted")
    with pytest.raises(KeyError):
        is_sig("universalism", "unknown contrast")
