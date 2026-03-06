"""
Country indices module.

Load and standardize country-level indices from multiple external sources (CSV, Excel)
into a unified DataFrame with standardized country fields:

- country_original, country_code_original: as in source
- country_name: canonical name (title case)
- country_code: ISO 3166-1 alpha-3 (from pycountry; None if not a country)
- country_id: lowercase, spaces → underscore (stable id for grouping)
- is_country: True when country_name is a country, False for aggregates/regions (World, Bavaria, etc.)
- index_name: human-readable metric name
- index_code: code-friendly identifier (<source>_<simplified name>)
- index_value, year
"""

from .api import CountryIndices
from .cluster import CountryClusterer, cluster_countries,cluster_countries_from_matrix
from .normalize import resolve, ResolvedCountry
from .schema import STANDARD_COLUMNS
from .config import get_similarity_matrices

__all__ = [
    "CountryIndices",
    "CountryClusterer",
    "cluster_countries",
    'cluster_countries_from_matrix',
    "STANDARD_COLUMNS",
    "resolve",
    "ResolvedCountry",
    "get_similarity_matrices",
]
