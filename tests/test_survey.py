"""libs.survey: descriptives, demographics, validation and annotation"""

import json

import pandas as pd
import pytest

from libs.survey import annotation, demographics as dem, descriptives as sd, validation as val
from libs.survey.questions import QUESTIONS, Question, file_stem, skipped_label_default


@pytest.fixture
def freq(tmp_path):
    """SI frequencies in the ``variable, column, value, n`` layout."""
    rows = [("SA1: Being lucky", "Very positive impact", 30), ("SA1: Being lucky", "Neutral impact", 50),
            ("SA1: Being lucky", "Very negative impact", 15), ("SA1: Being lucky", "-99", 5),
            ("SA1: Being a woman", "Somewhat positive impact", 40), ("SA1: Being a woman", "Neutral impact", 60),
            ("SD8 Finances", "Fine", 70), ("SD8 Finances", "Hard", 20), ("SD8 Finances", "No answer", 10)]
    df = pd.DataFrame(rows, columns=["variable", "value", "n"]).assign(column="c")
    df.to_csv(tmp_path / "si.csv", index=False)
    return sd.load_frequencies(tmp_path / "si.csv")


def test_load_frequencies(freq):
    assert sd.available_questions(freq) == ["SA1", "SD8"]
    assert not sd.is_multi_select(freq, "SA1")
    counts = sd.question_counts(freq, "SD8")
    assert "No answer" not in counts.columns
    assert "No answer" in sd.question_counts(freq, "SD8", keep_unanswered=True).columns


def test_skipped_label(tmp_path):
    assert sd.skipped_label("SA1", tmp_path) == "Do not know" == skipped_label_default("SA9")
    assert sd.skipped_label("SD1", tmp_path) == "No answer"
    (tmp_path / "SD1.json").write_text(json.dumps({"1": "Male", "-99": "Skipped"}))
    assert sd.skipped_label("SD1", tmp_path) == "Skipped"
    assert sd.label_order("SD1", tmp_path) == ["Male", "Skipped"]


def test_order_answers():
    counts = pd.Series({"Other": 1, "b": 5, "a": 9, "c": 2})
    assert list(sd.order_answers(counts, "frequency").index) == ["a", "b", "c", "Other"]
    assert list(sd.order_answers(counts, ["C", "A"]).index) == ["C", "A", "b", "Other"]
    years = pd.Series({"1990": 1, "-99": 3, "1980": 2})
    assert list(sd.order_answers(years, "numeric").index) == ["-99", "1980", "1990"]


def test_shares_and_tail():
    pct = sd.shares(pd.Series({"a": 6, "b": 3, "c": 1}))
    assert pct.sum() == pytest.approx(100)
    collapsed = sd.collapse_tail(pct.to_frame("pct"), 0.6)
    assert list(collapsed.index) == ["a", "Others"]
    assert collapsed["pct"].sum() == pytest.approx(100)


def test_harmonize_targeted():
    gender = pd.Series({"male": 5, "mostly_male": 1, "female": 3, "andy": 1})
    assert sd.harmonize_targeted(gender, "inferred_gender").to_dict() == {
        "Female": 3, "Male": 6, "Unknown": 1}
    countries = pd.Series({"United States of America": 2, "United States": 1, "N/A": 4})
    assert sd.harmonize_targeted(countries, "country").to_dict() == {"United States": 3, "Unknown": 4}


def test_item_and_answer_shares(freq):
    pct, size = sd.item_shares(freq, "SA1", QUESTIONS["SA1"])
    assert pct.sum(axis=1).tolist() == pytest.approx([100, 100])
    assert list(pct.columns)[-1] == "Do not know"           # "-99" relabelled, residual last
    pct, size = sd.answer_shares(freq, "SD8", Question("vbar", "finances", None, order=None))
    assert pct.to_dict() == pytest.approx({"Fine": 70 / 90 * 100, "Hard": 20 / 90 * 100})
    assert size == "n = 90"


def test_impact_shares(freq):
    table = sd.impact_shares(freq, "SA1")
    assert table.loc["Being lucky", "positive"] == 30.0
    assert table.loc["Being lucky", "do not know"] == 5.0
    assert (table["n"] == 100).all()


def test_age_counts():
    years = pd.Series({"1990": 2, "2000": 1, "-99": 5})
    age = sd.age_counts(years, 2025)
    assert age.to_dict() == {25: 1, 35: 2}


def test_file_stem():
    assert file_stem("SA1") == "SA1_success_factors_hiring_hbar"
    assert file_stem("SD4") == "SD4_country_residence_respondents_vs_targeted"


# ---------------------------------------------------------------------------
# demographics
# ---------------------------------------------------------------------------
def test_norm_name_and_country():
    assert dem.norm_name("  José  O'Neil-Smith ") == "jose o neil smith"
    assert dem.norm_name("123") is None
    assert dem.norm_country("Viet Nam") == "Vietnam"
    assert dem.norm_country("Germany (Federal Republic)") == "Germany"
    assert dem.norm_country("united states of america") == "United States"


def test_filters_label():
    assert dem.filters_label(1, "2026-01-01") == "finished == 1, startDate < 2026-01-01, consent given"
    assert "startDate >= 2025-01-01" in dem.filters_label(0, "2026-01-01", "2025-01-01")


def test_collapse_matches():
    match = pd.DataFrame({"response_id": ["r1", "r1", "r2"], "em_email": ["a", "b", "c"],
                          "em_country": ["DE", "DE", "FR"], "em_inferred_gender": ["male", "female", "male"],
                          "em_inferred_race": ["white", "white", None]})
    out = dem.collapse_matches(match).set_index("response_id")
    assert out.at["r1", "em_country"] == "DE"
    assert out.at["r1", "em_inferred_gender"] is None      # candidates disagree
    assert out.at["r1", "n_emails"] == 2


def test_align_distributions_is_deterministic():
    s = pd.Series({"b": 1, "a": 1, "Unknown": 2, "c": 4})
    m = pd.Series({"c": 4, "a": 1, "b": 1})
    out = dem.align_distributions(s, m)
    assert list(out.index) == ["c", "a", "b", "Unknown"]   # ties alphabetical, residual last
    assert list(dem.align_distributions(s, m, top_coverage=0.5).index) == ["c", "Others", "Unknown"]


def test_confusion_counts():
    data = pd.DataFrame({"survey": ["A", "A", "B"], "meta": ["A", "B", "B"]})
    c = dem.confusion_counts(data)
    assert c.index.name == "reported" and c.columns.name == "inferred"
    assert c.loc["A", "B"] == 1


# ---------------------------------------------------------------------------
# validation and annotation
# ---------------------------------------------------------------------------
def test_validation_tables():
    confusion = pd.DataFrame([[8, 2, 1], [1, 9, 0], [0, 0, 5]],
                             index=["Female", "Male", "Prefer not to disclose"],
                             columns=["Female", "Male", "Unknown"])
    assert list(val.comparable(confusion).index) == ["Female", "Male"]
    shares = val.share_table(confusion)
    assert shares["reported"].sum() == pytest.approx(1)
    assert val.total_variation(confusion) == pytest.approx(0.05)

    ann = pd.DataFrame({"n_candidates": ["1", "2", "1"], "label": ["correct", "incorrect", "unsure"]})
    ann["several"] = ann["n_candidates"].astype(int) > 1
    table = val.verification_table(ann).set_index("candidate emails")
    assert table.at["any", "share correct"] == 0.5 and table.at["any", "unsure"] == 1


def test_draw_sample(tmp_path):
    match = pd.DataFrame({"response_id": ["r1", "r1", "r2", "r3"], "survey_name": ["x", "x", "y", "z"],
                          "em_email": ["a", "b", "c", "d"]})
    sample = annotation.draw_sample(match, seed=1, size=2)
    assert len(sample) == 2 and sample["label"].isna().all()
    assert sample.equals(annotation.draw_sample(match, seed=1, size=2))   # reproducible
    with pytest.raises(ValueError):
        annotation.draw_sample(match, seed=1, size=5)
    assert annotation.annotation_path(tmp_path / "m.parquet", tmp_path, 2).name == "m_annotation_size2.csv"
