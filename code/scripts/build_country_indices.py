#!/usr/bin/env python3
"""Country indices: standardized values, clusters, correlations and HTML report.

Loads every configured country index (data/external/country_indices, cached
in --cache-file) in three modes of picking one year per country and index
(latest year, fullest recent year, latest available), clusters the countries
on each index, and writes to --out-dir, per <mode>:

  year_selection_log_<mode>.csv       year picked per index
  country_clusters_<mode>.csv         cluster of each country per index
  country_indices_pivoted_<mode>.csv  countries x indices

and to <out-dir>/plots/ the index correlation and clustering similarity
(ARI, NMI) heatmaps and country_clusters_report.html (with zipped downloads).
Exploration plots of the indices are in code/notebooks/1_country_indices.ipynb.

Example (from the repository root):
  python code/scripts/build_country_indices.py
"""

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.country import pipeline  # noqa: E402
from libs.html import build_country_cluster_report_context, render_country_cluster_report  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import make_parser  # noqa: E402
from libs.utils.ios import ensure_dir  # noqa: E402
from libs.visuals import country as country_visuals  # noqa: E402
from libs.visuals import matrix as matrix_visuals  # noqa: E402


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--cache-file", type=Path, default=paths.COUNTRY_INDICES_CACHE,
                    help="standardized indices of all years; built from the sources if "
                         "missing (default: %(default)s)")
    ap.add_argument("--out-dir", type=Path, default=paths.COUNTRY_INDICES_DIR,
                    help="folder for the tables; figures and report go to <out-dir>/plots "
                         "(default: %(default)s)")
    ap.add_argument("--readme", type=Path, default=paths.COUNTRY_INDICES_SOURCES / "README.md",
                    help="sources README, for the metric descriptions in the report")
    ap.add_argument("--n-clusters", type=int, default=5, help="clusters per index")
    ap.add_argument("--seed", type=int, default=42,
                    help="random seed of the KMeans clustering, for reproducible clusters")
    ap.add_argument("--full-year-k", type=int, default=5,
                    help="recent years tried by the fullest-recent-year mode")
    ap.add_argument("--threshold", type=float, default=0.8,
                    help="|r|, ARI and NMI above which two indices count as redundant")
    ap.add_argument("--author", default="Lisette Espin-Noboa", help="author named in the report")
    args = ap.parse_args()
    out_dir, plots_dir = ensure_dir(args.out_dir), ensure_dir(args.out_dir / "plots")

    # --- load, cluster, correlate -----------------------------------------------
    results = pipeline.load_modes(args.cache_file, k=args.full_year_k)
    pipeline.analyse(results, n_clusters=args.n_clusters, seed=args.seed)
    redundancy = pipeline.redundancy(results, args.threshold, args.threshold)

    # --- tables -------------------------------------------------------------------
    files = {}
    for mode, r in results.items():
        files[mode] = {   # in the order of the report's downloads
            f"country_clusters_{mode}.csv": (r.countries_clustered, {}),
            f"country_indices_pivoted_{mode}.csv": (r.pivoted, {}),
            f"year_selection_log_{mode}.csv": (r.year_selection, {"index": False}),
        }
        for name, (df, kwargs) in files[mode].items():
            df.to_csv(out_dir / name, **kwargs)
            print("saved", out_dir / name)

    # --- figures ------------------------------------------------------------------
    for mode, r in results.items():
        fn = plots_dir / f"index_correlation_heatmap_{mode}.pdf"
        country_visuals.plot_correlation_heatmap(r.correlation, save_path=fn, show=False)
        for metric, spec in pipeline.similarity_eval(r, args.threshold).items():
            fn = plots_dir / f"country_clusters_similarity_{metric}_{mode}.pdf"
            matrix_visuals.plot_symmetric_heatmap(spec["df"], title=spec["title"], cbar_label=metric,
                                                  save_path=fn, show=False, dpi=600,
                                                  figsize=(16, 16))
            print("saved", fn)

    # --- HTML report ----------------------------------------------------------------
    report_path = plots_dir / "country_clusters_report.html"
    modes = {mode: {"label": label,
                    "df_countries_clustered": results[mode].countries_clustered,
                    "df_latest": results[mode].indices,
                    "files": [(name, (out_dir / name).resolve()) for name in files[mode]]}
             for mode, label in pipeline.MODES.items()}
    per_mode = lambda key: {m: redundancy[m][key] for m in pipeline.MODES}  # noqa: E731
    context = build_country_cluster_report_context(
        modes, datetime.now().strftime("%Y-%m-%d %H:%M"), args.author,
        report_path=report_path, readme_path=args.readme,
        common_files=[("country_indices.parquet", args.cache_file.resolve())],
        zip_data_files=True,
        corr_mat={m: results[m].correlation for m in pipeline.MODES},
        df_corr_nonredundant=per_mode("corr_nonredundant"),
        corr_kept_by_threshold=per_mode("corr_kept"),
        clusters_kept_by_threshold=per_mode("clusters_kept"),
        df_clusters_nonredundant=per_mode("clusters_nonredundant"),
    )
    render_country_cluster_report(context, report_path)
    print("saved", report_path)


if __name__ == "__main__":
    main()
