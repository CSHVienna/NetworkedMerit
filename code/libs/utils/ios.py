"""IO helpers."""

from pathlib import Path
from typing import Union


def ensure_dir(path: Union[str, Path]) -> Path:
	"""Create a directory if it does not exist and return its Path.

	Uses ``Path.mkdir`` with ``parents=True`` so nested folders are created
	as needed. If the path already exists, it is left untouched.
	"""

	if path is None:
		raise ValueError("path must not be None")

	directory = Path(path)
	directory.mkdir(parents=True, exist_ok=True)
	return directory
