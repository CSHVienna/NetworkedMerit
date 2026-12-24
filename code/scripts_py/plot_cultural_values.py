#!/usr/bin/env python3
"""SI figures of the cultural values: world map + ranked bars, one per dimension.

Reads <input-dir>/country_<name>.csv (the model z-scores) and writes
<out-dir>/map-bars_<name>_<ncols>col.<ext>. All figures share the x range,
bar height, width and country-label column, so they look alike side by side.
PDF export needs kaleido; --ext html gives an interactive figure.

Examples (from the repository root):
  python code/scripts_py/plot_cultural_values.py --ncols 3 --width 730 --row-height 12
  python code/scripts_py/plot_cultural_values.py universalism --ext html
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.country import CULTURAL_VALUES, load_cultural_values  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import add_figure_args, make_parser  # noqa: E402
from libs.visuals.maps import plot_world_map_bars  # noqa: E402


def main():
    ap = make_parser(__doc__)
    ap.add_argument("names", nargs="*", metavar="NAME",
                    help=f"dimensions to plot (default: all of {', '.join(CULTURAL_VALUES)})")
    ap.add_argument("--input-dir", type=Path, default=paths.CULTURAL_INDICES_DIR,
                    help="folder with the country_<name>.csv files (default: %(default)s)")
    ap.add_argument("--ncols", type=int, default=3,
                    help="bar columns; 3 fits figure + caption on one A4 page (default)")
    ap.add_argument("--width", type=int, default=730, help="figure width in px")
    ap.add_argument("--row-height", type=float, default=12, help="px per bar")
    ap.add_argument("--no-values", action="store_true", help="do not print values on the bars")
    ap.add_argument("--descending", action="store_true",
                    help="bars from high to low (default: from the most negative to the most positive)")
    add_figure_args(ap, paths.CULTURAL_VALUES_PLOTS_DIR, version=False)
    args = ap.parse_args()
    unknown = set(args.names) - set(CULTURAL_VALUES)
    if unknown:
        ap.error(f"unknown dimension(s): {', '.join(sorted(unknown))}")

    # shared layout over all dimensions, so a re-plotted figure matches the others
    dfs = {n: load_cultural_values(n, args.input_dir) for n in CULTURAL_VALUES}
    lim = max(df["value"].abs().max() for df in dfs.values()) * 1.05
    label_chars = max(df["country"].str.len().max() for df in dfs.values())

    for name in args.names or list(CULTURAL_VALUES):
        for ext in args.ext:
            fn = args.out_dir / f"map-bars_{name}_{args.ncols}col.{ext}"
            plot_world_map_bars(
                dfs[name], **{**CULTURAL_VALUES[name], "vmid": 0.0},  # z-scores: neutral at 0
                xlim=(-lim, lim), ncols=args.ncols, figsize=(args.width, None),
                row_height=args.row_height, label_chars=label_chars,
                values=not args.no_values, ascending=not args.descending, fn=fn)
            print("saved", fn)


if __name__ == "__main__":
    main()
