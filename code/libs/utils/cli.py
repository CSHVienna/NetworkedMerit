"""Command-line helpers shared by the scripts in code/scripts_py/.

Every script reads and writes the paths given as arguments; the defaults come
from `libs.utils.paths` and follow the data/ results/ plots/ layout.
"""

import argparse
from pathlib import Path

from libs.utils.constants import ALPHA


def make_parser(doc: str | None) -> argparse.ArgumentParser:
    """Argument parser showing the script docstring (examples included) in --help."""
    return argparse.ArgumentParser(description=doc, allow_abbrev=False,
                                   formatter_class=argparse.RawDescriptionHelpFormatter)


def add_figure_args(parser: argparse.ArgumentParser, out_dir: Path, *,
                    version: bool = True, ext: tuple[str, ...] = ("pdf",)) -> None:
    """Add --out-dir, --ext (one or more formats) and, optionally, --version."""
    parser.add_argument("--out-dir", type=Path, default=out_dir,
                        help="folder for the figures (default: %(default)s)")
    parser.add_argument("--ext", nargs="+", default=list(ext),
                        help="figure formats, e.g. pdf png (default: %(default)s)")
    if version:
        parser.add_argument("--version", default=None,
                            help="version tag added to the file name as _v<VERSION>")


def add_alpha_arg(parser: argparse.ArgumentParser) -> None:
    """Add --alpha, the significance threshold of the interaction tests."""
    parser.add_argument("--alpha", type=float, default=ALPHA,
                        help="significance threshold (default: %(default)s)")


def check_dirs(parser: argparse.ArgumentParser, args: argparse.Namespace, *names: str) -> None:
    """Fail when a directory argument points to a file or looks like a file name."""
    for name in names:
        path, flag = Path(getattr(args, name)), "--" + name.replace("_", "-")
        if path.exists() and not path.is_dir():
            parser.error(f"{flag} must be a directory, got existing file: {path}")
        if path.suffix:
            parser.error(f"{flag} must be a directory, not a file name: {path}")
