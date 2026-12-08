"""libs.effects: loaders, multiple testing and the SI LaTeX tables"""

import numpy as np
import pandas as pd
import pytest

import synthetic
from libs.effects import loaders, moderation, multiple_testing
from libs.effects.contrasts import line_order
from libs.effects import predprob_tables as pt
from libs.utils.constants import CULTURAL_DIMENSIONS


def test_load_fig2(tmp_path):
    synthetic.fig2_table().to_csv(tmp_path / "fig2.csv", index=False)
    df = loaders.load_fig2(tmp_path / "fig2.csv")
    assert list(df.columns) == ["domain", "signal", "level", "ame", "ci_low", "ci_high"]
    assert df["domain"].notna().all()
    assert df.iloc[0]["signal"] == "Broker advantages"
    # a table already in the long layout is returned as is
    assert loaders.normalize_fig2(df) is df


def test_load_fig3(fig3_files):
    df = loaders.load_fig3(fig3_files / "values.csv", fig3_files / "pvalues.csv")
    assert {"cultural_index", "conf_low", "conf_high", "index_name", "_significant"} <= set(df)
    assert set(df["index_name"]) == {d.label for d in CULTURAL_DIMENSIONS.values()}
    assert 0 < df["_significant"].mean() < 1


def test_load_fig3_bh(fig3_files):
    # alpha between the synthetic p (.0027) and its BH-adjusted q (.0054)
    raw, bh = (loaders.load_fig3(fig3_files / "values.csv", fig3_files / "pvalues.csv",
                                 alpha=0.005, use_bh=use_bh) for use_bh in (False, True))
    assert raw["_significant"].any() and not bh["_significant"].any()


def test_load_fig3_unknown_panel(fig3_files):
    values = pd.read_csv(fig3_files / "values.csv").assign(panel="z_unknown")
    values.to_csv(fig3_files / "values.csv", index=False)
    with pytest.raises(KeyError):
        loaders.load_fig3(fig3_files / "values.csv", fig3_files / "pvalues.csv")


def test_respondent_stats(fig3_files):
    stats = loaders.respondent_index_stats(fig3_files / "countries.csv", fig3_files)
    assert list(stats.index) == list(CULTURAL_DIMENSIONS)
    assert stats.at["collectivism", "J"] == 11          # one country without a value
    st = stats.loc["universalism"]
    # the points of the SI-table files (synthetic: -1, 0, 1 with SD 1)
    assert (st["low"], st["mean"], st["high"], st["sd"]) == (-1, 0, 1, 1)
    assert st["low"] == pytest.approx(st["mean"] - st["sd"])
    ranges = loaders.respondent_sd_range(fig3_files)
    assert ranges["Universalism"] == {"low": -1.0, "mean": 0.0, "high": 1.0}


def test_bh_table(fig3_files):
    df = multiple_testing.bh_table(fig3_files / "pvalues.csv")
    assert len(df) == 80 and set(df["status"]) <= set(multiple_testing.STATUSES)
    assert (df["p_bh"] >= df["p"] - 1e-12).all()
    summary = multiple_testing.bh_summary(df)
    assert summary.loc["Total", "tests"] == 80


def test_predprob_tables(fig3_files):
    st = loaders.respondent_index_stats(fig3_files / "countries.csv", fig3_files).loc["universalism"]
    tbl = synthetic.predprob_values()
    tbl["row_order"] = tbl["row_order"].astype(int)

    original = pt.make_table("universalism", st, tbl)
    assert original.startswith(r"\begin{table}[!h]") and r"\multirow" in original
    assert pt.TABLE_SPECS["universalism"].label in original

    compact = pt.make_table_compact("universalism", st, tbl)
    assert r"0.500\,{\fontsize{6}{7}\selectfont(0.010)}" in compact
    assert r"\definecolor" not in compact

    fig3 = pt.make_table_compact("universalism", st, tbl, pt.FIG3_STYLE)
    assert r"\definecolor{grpR}{HTML}{1267B3}" in fig3 and "R1\\; Broker advantage" in fig3

    grey_style = pt.CompactStyle(figure3_order=True, grey_nonsignificant=True)
    grey = pt.make_table_compact("universalism", st, tbl, grey_style,
                                 lambda contrast: contrast != "Same gender")
    assert r"\textcolor{gray}{Same gender}" in grey and "Rows in grey" in grey


def test_significance_lookup(fig3_files):
    is_sig = pt.significance_lookup(fig3_files / "pvalues.csv")
    assert is_sig("universalism", "Referred by someone trusted")
    assert not is_sig("universalism", "Not referred by someone trusted")
    with pytest.raises(KeyError):
        is_sig("universalism", "unknown contrast")
    # alpha between the synthetic p (.0027) and its BH-adjusted q (.0054)
    assert not pt.significance_lookup(fig3_files / "pvalues.csv", alpha=0.005, use_bh=True)(
        "universalism", "Referred by someone trusted")


def test_moderation_summary(fig3_files):
    bh = multiple_testing.bh_table(fig3_files / "pvalues.csv")
    sd = moderation.change_at_sd(fig3_files)
    assert len(sd) == 80 and set(sd["line"]) == set(line_order())
    assert np.allclose(sd["delta"], 0.02)                                   # Low -> High
    full = moderation.change_full_range(fig3_files / "values.csv")
    assert len(full) == 80 and (full["x_low"] == -2).all() and (full["x_high"] == 2).all()

    raw = moderation.moderation_summary(sd, bh)
    assert raw["p"].notna().all() and raw["significant"].equals(raw["p"] < 0.05)
    adjusted = moderation.moderation_summary(sd, bh, use_bh=True)
    assert adjusted["significant"].equals(adjusted["p_bh"] < 0.05) and not adjusted["lost_after_bh"].any()
    assert (raw["lost_after_bh"] == (raw["significant"] & ~adjusted["significant"])).all()
