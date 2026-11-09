"""Loaders for different file formats (CSV, Excel)."""

from .base import BaseLoader, LoaderResult
from .csv_loader import CSVLoader
from .xlsx_loader import XLSXLoader

__all__ = ["BaseLoader", "LoaderResult", "CSVLoader", "XLSXLoader"]
