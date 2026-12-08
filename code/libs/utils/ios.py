"""File input/output helpers."""

import zipfile
from pathlib import Path
from typing import Any, Callable

import pandas as pd


def ensure_dir(path: str | Path) -> Path:
    """Create ``path`` (and its parents) if missing and return it as a Path."""
    if path is None:
        raise ValueError("path must not be None")
    directory = Path(path)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def output_stem(out_dir: str | Path, name: str, version: str | None = None) -> Path:
    """``<out_dir>/<name>[_v<version>]`` (no extension)."""
    return Path(out_dir) / (f"{name}_v{version}" if version else name)


def save_figure(fig, stem: str | Path, exts=("pdf",), close: bool = True) -> list[Path]:
    """Save a matplotlib figure as ``<stem>.<ext>`` for every extension.

    Creates the folder, saves with a tight bounding box at the resolution of
    `paper.mplstyle` (its savefig.dpi, whether or not the style is in use; it
    only affects rasterized parts of a PDF) and closes the figure (unless
    ``close`` is False). Returns the written paths.
    """
    import matplotlib
    import matplotlib.pyplot as plt

    from libs.visuals.style import PAPER_STYLE

    dpi = matplotlib.rc_params_from_file(PAPER_STYLE, use_default_template=False)["savefig.dpi"]
    stem = Path(stem)
    ensure_dir(stem.parent)
    paths = [stem.with_name(f"{stem.name}.{ext.lstrip('.')}") for ext in exts]
    for path in paths:
        fig.savefig(path, dpi=dpi, bbox_inches="tight")
    if close:
        plt.close(fig)
    return paths


def read_zip_with_processors(zip_path: str | Path,
                             processors: dict[str, Callable[[pd.DataFrame], Any]],
                             **kwargs) -> dict[str, Any]:
    """Read CSVs from a zip file and pass each through its processor.

    ``processors`` maps a CSV name inside the zip (without ``.csv``) to a
    function taking its DataFrame; ``kwargs`` go to ``pd.read_csv``. Returns
    ``{name: processor(df)}``. Raises FileNotFoundError for a missing zip and
    KeyError for a CSV missing from it.
    """
    zip_path = Path(zip_path)
    if not zip_path.exists():
        raise FileNotFoundError(f"Zip file not found: {zip_path}")

    results = {}
    with zipfile.ZipFile(zip_path, "r") as zip_file:
        for name, processor in processors.items():
            csv_name = f"{name}.csv"
            if csv_name not in zip_file.namelist():
                raise KeyError(f"CSV file '{csv_name}' not found in zip {zip_path}")
            with zip_file.open(csv_name) as csv_file:
                results[name] = processor(pd.read_csv(csv_file, **kwargs))
    return results
