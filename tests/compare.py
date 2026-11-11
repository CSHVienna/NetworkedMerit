"""Compare a generated output with its reference: figures pixel by pixel,
everything else byte by byte. Used by the regression tests."""

import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

HAVE_PDFTOPPM = shutil.which("pdftoppm") is not None


def _pdf_pages(pdf: Path, dpi: int = 100) -> list[np.ndarray]:
    """Pages of a PDF as RGB arrays (rasterized with pdftoppm)."""
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", str(pdf), f"{d}/p"], check=True)
        return [np.asarray(Image.open(p).convert("RGB")) for p in sorted(Path(d).glob("*.png"))]


def difference(new: Path, reference: Path) -> str | None:
    """None when ``new`` looks the same as ``reference``, else what differs."""
    if not new.exists():
        return f"{new} was not written"
    if new.suffix == ".pdf":
        a, b = _pdf_pages(new), _pdf_pages(reference)
        if len(a) != len(b):
            return f"{len(a)} vs {len(b)} pages"
        for x, y in zip(a, b):
            if x.shape != y.shape:
                return f"size {x.shape} vs {y.shape}"
            n = int((x != y).any(axis=2).sum())
            if n:
                return f"{n} pixels differ ({n / x.shape[0] / x.shape[1]:.3%})"
        return None
    return None if new.read_bytes() == reference.read_bytes() else "content differs"
