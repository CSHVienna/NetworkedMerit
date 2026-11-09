"""IO helpers."""

import zipfile
from io import BytesIO
from pathlib import Path
from typing import Union, Callable, Dict, Any, Optional
import pandas as pd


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


def read_zip_with_processors(
	zip_path: Union[str, Path],
	processors: Dict[str, Callable[[pd.DataFrame], Any]],
	**kwargs
) -> Dict[str, Any]:
	"""Read a zip file and process CSV files with respective processor functions.

	Parameters
	----------
	zip_path : Union[str, Path]
		Path to the zip file.
	processors : Dict[str, Callable[[pd.DataFrame], Any]]
		Dictionary mapping CSV filenames (without .csv) to processor functions.
		Example: {'authors': process_authors, 'citations': process_citations}
		Each processor function receives a pandas DataFrame.

	Returns
	-------
	Dict[str, Any]
		Dictionary mapping CSV filenames to their processed results.

	Raises
	------
	FileNotFoundError
		If zip file doesn't exist.
	KeyError
		If a specified CSV file is not found in the zip.

	Examples
	--------
	>>> def process_authors(df):
	...     return df[['author_id', 'name']]
	>>> 
	>>> def process_citations(df):
	...     return df.groupby('source_id').size()
	>>> 
	>>> processors = {
	...     'authors': process_authors,
	...     'citations': process_citations,
	...     'institutions': lambda df: df.drop_duplicates(),
	...     'publications': lambda df: df[df['year'] >= 2020]
	... }
	>>> 
	>>> results = read_zip_with_processors('data.zip', processors)
	"""
	zip_path = Path(zip_path)

	if not zip_path.exists():
		raise FileNotFoundError(f"Zip file not found: {zip_path}")

	results = {}

	with zipfile.ZipFile(zip_path, 'r') as zip_file:
		for name, processor in processors.items():
			csv_name = f"{name}.csv"

			if csv_name not in zip_file.namelist():
				raise KeyError(f"CSV file '{csv_name}' not found in zip {zip_path}")

			# Read CSV directly from zip
			with zip_file.open(csv_name) as csv_file:
				df = pd.read_csv(csv_file, **kwargs)
				results[name] = processor(df)

	return results
