"""Shared test setup: `libs` on the path, a headless matplotlib backend, and
the opt-in end-to-end regression tests (``pytest --regression``)."""

import sys
from pathlib import Path

import matplotlib
import pytest

matplotlib.use("Agg")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))

import synthetic  # noqa: E402  (needs `libs` on the path)


@pytest.fixture
def fig3_files(tmp_path):
    """Synthetic Figure 3 inputs in ``tmp_path``: values.csv, pvalues.csv,
    countries.csv and the SI-table probability files at the respondent mean -/+ 1 SD."""
    values, pvalues = synthetic.fig3_tables()
    values.to_csv(tmp_path / "values.csv", index=False)
    pvalues.to_csv(tmp_path / "pvalues.csv", index=False)
    synthetic.country_indices().to_csv(tmp_path / "countries.csv", index=False)
    synthetic.write_predprob_mean_sd(tmp_path)
    return tmp_path


def pytest_addoption(parser):
    parser.addoption("--regression", action="store_true",
                     help="also run the end-to-end regression tests on the real data "
                          "(several minutes; outputs go to a temporary folder)")


def pytest_configure(config):
    config.addinivalue_line("markers", "regression: end-to-end run of a script on the real "
                                       "data, compared with plots/ and results/post/")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--regression"):
        return
    skip = pytest.mark.skip(reason="needs --regression")
    for item in items:
        if "regression" in item.keywords:
            item.add_marker(skip)
