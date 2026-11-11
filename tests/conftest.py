"""Shared test setup: `libs` on the path, a headless matplotlib backend, and
the opt-in end-to-end regression tests (``pytest --regression``)."""

import sys
from pathlib import Path

import matplotlib
import pytest

matplotlib.use("Agg")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))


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
