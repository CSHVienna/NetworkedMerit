"""Figure 2: forest plot of the overall average marginal effects (AME).

Reads results/effects/fig2.csv and writes
<out-dir>/ame_plot_overall[_v<version>].<ext> (default out-dir:
plots/ame). PNGs get a title, PDFs do not. Paths are resolved from
the repository root, so the script runs from any directory.

Examples:
  python code/scripts/plot_AME_overall.py --version 2
  python code/scripts/plot_AME_overall.py --version 2 --ext pdf png
"""

import argparse
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[2]  # <root>/code/scripts/this_file.py
sys.path.append(str(ROOT / "code" / "libs"))
from visuals.ame_forest_plot import plot_ame_forest  # noqa: E402

TITLE = "Overall average marginal effects (AME)"


def run(input_fn, out_dir, version, exts):
    df = pd.read_csv(input_fn)
    out_dir.mkdir(parents=True, exist_ok=True)
    for ext in exts:
        fig, _ = plot_ame_forest(df,
                                 figsize=(11, 8),
                                 group_legend=True)
        if ext == "png":   # titled preview; PDFs (paper) stay untitled
            fig.suptitle(TITLE, y=1.02, fontsize=14)
        tag = f"_v{version}" if version else ""
        output_fn = out_dir / f"ame_plot_overall{tag}.{ext}"
        fig.savefig(output_fn, dpi=300, bbox_inches="tight")
        plt.close(fig)
        print("saved", output_fn)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=ROOT / "results" / "effects" / "fig2.csv")
    parser.add_argument("--version", default=None,
                        help="version tag in the output name (none by default)")
    parser.add_argument("--ext", nargs="+", default=["pdf"],
                        help="figure formats (png gets a title, pdf does not)")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "plots" / "ame",
                        help="output folder")
    args = parser.parse_args()

    sns.set_context('paper', 1.5)
    run(args.input, args.out_dir, args.version, args.ext)
