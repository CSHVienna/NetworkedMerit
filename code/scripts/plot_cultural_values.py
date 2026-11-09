#!/usr/bin/env python3
"""Cultural-values figures: world map + ranked bars, one per dimension.

Script version of "Figures 7–10" in code/notebooks/2_country_indices_maps.ipynb
(the notebook holds the exploratory variants: plain maps, 2x2 grid, ranked
bars, heatmap). Reads results/cultural_indices/country_<name>.csv (the model
z-scores) and writes plots/cultural_values/map-bars_<name>_<ncols>col.pdf.

All figures share the x range, bar height, width and country-label column, so
they look alike side by side. Needs kaleido for PDF export.

Example:
  python code/scripts/plot_cultural_values.py
  python code/scripts/plot_cultural_values.py universalism --ext png
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # <root>/code/scripts/this_file.py
sys.path.insert(0, str(ROOT / "code"))
from libs.country import CULTURAL_VALUES, load_cultural_values  # noqa: E402
from libs.visuals.maps import plot_world_map_bars  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", metavar="NAME",
                    help=f"dimensions to plot (default: all of {', '.join(CULTURAL_VALUES)})")
    ap.add_argument("--ncols", type=int, default=3,
                    help="bar columns; 3 fits figure + caption on one A4 page (default)")
    ap.add_argument("--width", type=int, default=730, help="figure width in px")
    ap.add_argument("--row-height", type=float, default=12, help="px per bar")
    ap.add_argument("--no-values", action="store_true", help="do not print values on the bars")
    ap.add_argument("--ext", default="pdf", help="pdf (kaleido) or html")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "plots" / "cultural_values")
    args = ap.parse_args()
    unknown = set(args.names) - set(CULTURAL_VALUES)
    if unknown:
        ap.error(f"unknown dimension(s): {', '.join(sorted(unknown))}")

    # Shared layout is computed over all dimensions, even when plotting a few,
    # so a re-plotted figure still matches the others.
    dfs = {n: load_cultural_values(n) for n in CULTURAL_VALUES}
    lim = max(df["value"].abs().max() for df in dfs.values()) * 1.05
    label_chars = max(df["country"].str.len().max() for df in dfs.values())

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name in args.names or list(CULTURAL_VALUES):
        fn = args.out_dir / f"map-bars_{name}_{args.ncols}col.{args.ext}"
        plot_world_map_bars(
            dfs[name], **{**CULTURAL_VALUES[name], "vmid": 0.0},  # z-scores: neutral at 0
            xlim=(-lim, lim), ncols=args.ncols, figsize=(args.width, None),
            row_height=args.row_height, label_chars=label_chars,
            values=not args.no_values, fn=fn)
        print("saved", fn)


if __name__ == "__main__":
    main()
