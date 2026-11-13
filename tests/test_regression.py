"""End-to-end regression: each script, run on the real data, reproduces the
figures in plots/ and the tables in results/post/ (``pytest --regression``).

Outputs are written to a temporary folder; data/, results/ and plots/ are
only read. Figures are compared pixel by pixel, tables byte by byte.
"""

import re
import shutil
import subprocess
import sys

import pytest

from compare import HAVE_PDFTOPPM, difference
from libs.utils import paths

pytestmark = [pytest.mark.regression,
              pytest.mark.skipif(not HAVE_PDFTOPPM, reason="needs pdftoppm (poppler)")]

SCRIPTS = paths.CODE_DIR / "scripts"
# Reference files (paths relative to the root) that the code is known not to
# reproduce exactly; empty since the full rerun of 2026-11-11.
KNOWN_DIFFERENCES: set[str] = set()


def _latest_version(folder, stem):
    """Highest <N> of ``<folder>/<stem>_v<N>[_...].pdf``, the newest run_all.sh output
    (run_all.sh takes the versions as FIG2_VERSION / FIG3_VERSION); None if there is none."""
    found = [int(m.group(1)) for p in folder.glob(f"{stem}_v*.pdf")
             if (m := re.fullmatch(rf"{re.escape(stem)}_v(\d+)(_\w+)?\.pdf", p.name))]
    return str(max(found)) if found else None


FIG2_VERSION = _latest_version(paths.AME_PLOTS_DIR, "ame_plot_overall")
FIG3_VERSION = _latest_version(paths.PREDPROB_PLOTS_DIR, "pred_supergroups_RQ2-5")
FIG3 = ["--version", FIG3_VERSION]   # as in run_all.sh: the script's defaults are the paper figure


def run(*args):
    """Run a script (from the repository root) and fail with its output if it fails."""
    result = subprocess.run([sys.executable, str(SCRIPTS / args[0]), *map(str, args[1:])],
                            cwd=paths.ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-3000:]


def check(out_dir, ref_dir, names):
    """Each of ``names`` in ``out_dir`` matches the same file in ``ref_dir``."""
    for name in names:
        reference = ref_dir / name
        if not reference.exists():
            pytest.skip(f"no reference {reference}")
        rel = str(reference.relative_to(paths.ROOT))
        msg = difference(out_dir / name, reference)
        if rel in KNOWN_DIFFERENCES:
            continue
        assert msg is None, f"{rel}: {msg}"


@pytest.mark.parametrize("args, suffix", [([], ""), (["--signal-ids"], "_ids")], ids=["plain", "ids"])
def test_figure2(tmp_path, args, suffix):
    if FIG2_VERSION is None:
        pytest.skip("no ame_plot_overall_v<N>.pdf in plots/ame/")
    run("plot_AME_overall.py", "--version", FIG2_VERSION, *args, "--out-dir", tmp_path)
    check(tmp_path, paths.AME_PLOTS_DIR, [f"ame_plot_overall_v{FIG2_VERSION}{suffix}.pdf"])


@pytest.mark.parametrize("args, suffix", [
    (["--no-show-sd-range"], ""),
    (["--sd-range-style", "brackets"], "_sdbrackets"),
    (["--sd-range-style", "strip"], "_sdstrip"),
    ([], "_sdbox"),                                   # the default: paper figure
    (["--sd-range-style", "shade"], "_sdrange"),
], ids=["plain", "sdbrackets", "sdstrip", "sdbox", "sdrange"])
def test_figure3(tmp_path, args, suffix):
    if FIG3_VERSION is None:
        pytest.skip("no pred_supergroups_RQ2-5_v<N>.pdf in plots/predprob_culture/")
    run("plot_AME_culture.py", *FIG3, *args, "--out-dir", tmp_path)
    check(tmp_path, paths.PREDPROB_PLOTS_DIR, [f"pred_supergroups_RQ2-5_v{FIG3_VERSION}{suffix}.pdf"])


@pytest.mark.parametrize("range_", ["sd", "full"])
@pytest.mark.parametrize("bh", [False, True], ids=["raw", "bh"])
def test_figure3_summary(tmp_path, range_, bh):
    run("plot_AME_culture_summary.py", "--range", range_, *(["--bh"] if bh else []), "--out-dir", tmp_path)
    check(tmp_path, paths.PREDPROB_PLOTS_DIR, [f"fig3_moderation_summary_{range_}{'_bh' if bh else ''}.pdf"])


def test_cultural_values(tmp_path):
    run("plot_cultural_values.py", "--out-dir", tmp_path)
    check(tmp_path, paths.CULTURAL_VALUES_PLOTS_DIR,
          [f"map-bars_{n}_3col.pdf" for n in ("universalism", "collectivism", "power_distance",
                                              "traditionalism")])


def test_survey_descriptives(tmp_path):
    figs, tables = tmp_path / "plots", tmp_path / "tables"
    common = ["--keep-unanswered", "--out-dir", figs, "--tables-dir", tables]
    run("plot_survey_descriptives.py", "SA1", "SA3", "SD1", "SD2", "SD3", "SD4", "SD7", "SD8", *common)
    run("plot_survey_descriptives.py", "SD3_SD4", "--mobility-top", "25", "--mobility-others",
        "--mobility-annotate", "United States", "Australia", "Canada", "Italy", "Germany", "India",
        *common)
    run("plot_survey_descriptives.py", "SD3_SD4", "--mobility-top", "25", "--mobility-others",
        "--mobility-sideways", *common)
    names = sorted(p.relative_to(figs) for p in figs.rglob("*.pdf"))
    assert len(names) == 10
    check(figs, paths.DESCRIPTIVES_PLOTS_DIR, names)
    check(tables, paths.DESCRIPTIVES_DIR, sorted(p.name for p in tables.glob("*.csv")))


@pytest.mark.parametrize("question", ["SD1", "SD4", "SD7"])
@pytest.mark.parametrize("unique", [False, True], ids=["all", "unique"])
def test_reported_vs_inferred(tmp_path, question, unique):
    if not paths.SURVEY_EXPORT.exists():
        pytest.skip("survey export not available")
    # the match file is copied, so a rebuild could never touch data/
    shutil.copy(paths.NAME_MATCH_FILE, tmp_path / paths.NAME_MATCH_FILE.name)
    run("batch_compare_reported_vs_inferred_demographics.py", paths.SURVEY_EXPORT, "-q", question,
        "--finished", "--top-coverage", "1.0", *(["--unique-candidates"] if unique else []),
        "--out-dir", tmp_path, "--tables-dir", tmp_path, "--match-dir", tmp_path)
    stem = next(tmp_path.glob(f"{question}_*.pdf")).stem
    check(tmp_path, paths.INFERENCE_PLOTS_DIR, [f"{stem}.pdf"])
    check(tmp_path, paths.INFERENCE_VALIDATION_DIR, [f"{stem}_metrics.csv", f"{stem}_confusion.csv"])


def test_inference_validation(tmp_path):
    for f in paths.INFERENCE_VALIDATION_DIR.glob("SD*_vs_metadata*.csv"):   # inputs
        shutil.copy(f, tmp_path)
    run("build_inference_validation.py", "--tables-dir", tmp_path, "--out-dir", tmp_path)
    check(tmp_path, paths.INFERENCE_VALIDATION_DIR,
          [f"validation_{n}.csv" for n in ("match_verification", "agreement_summary",
                                           "shares_reported_vs_inferred", "shares_tvd")])
    check(tmp_path, paths.INFERENCE_PLOTS_DIR,
          [f"validation_{n}.pdf" for n in ("accuracy", "confusion_SD1_SD7",
                                           "country_precision_recall", "shares_reported_vs_inferred")])


def test_multiple_testing_and_tables(tmp_path):
    bh = tmp_path / paths.FIG3_PVALUES_BH_FILE.name
    run("build_multiple_testing.py", "--out", bh, "--out-dir", tmp_path)
    check(tmp_path, paths.MULTIPLE_TESTING_DIR, [bh.name])
    check(tmp_path, paths.PREDPROB_PLOTS_DIR, ["fig3_pvalues_bh.pdf"])

    run("build_predprob_tables.py", "--pvalues-file", bh, "--out-dir", tmp_path)
    check(tmp_path, paths.PREDPROB_TABLES_DIR, sorted(p.name for p in tmp_path.glob("*.tex")))


def test_country_indices(tmp_path):
    if not paths.COUNTRY_INDICES_CACHE.exists():
        pytest.skip("country indices cache not available")
    run("build_country_indices.py", "--out-dir", tmp_path)
    # clusters depend on the KMeans seed: only the seed-free outputs are compared
    for mode in ("latest_year", "latest_full_year", "latest_available"):
        check(tmp_path, paths.COUNTRY_INDICES_DIR,
              [f"year_selection_log_{mode}.csv", f"country_indices_pivoted_{mode}.csv"])
        check(tmp_path / "plots", paths.COUNTRY_INDICES_PLOTS_DIR, [f"index_correlation_heatmap_{mode}.pdf"])
