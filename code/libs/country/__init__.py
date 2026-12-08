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
from .cluster import CountryClusterer, cluster_all_indices, cluster_countries_from_matrix, cluster_countries_from_membership_table
from .cultural_values import (CULTURAL_VALUES, coverage_latex, coverage_summary,
                              cultural_values_long, load_cultural_values)
from .config import get_similarity_matrices, get_membership_vectors
from .normalize import resolve, short_name, standardize_countries, ResolvedCountry
from .redundancy import (
    compute_cluster_redundancy,
    compute_correlation_redundancy,
    correlation_redundant_pairs_df,
    kept_and_dropped_direct,
    redundant_pairs_and_dfs,
)
from .schema import MODE_LATEST_FULL_YEAR_PER_COUNTRY, STANDARD_COLUMNS

__all__ = [
    "CULTURAL_VALUES",
    "load_cultural_values",
    "cultural_values_long",
    "coverage_summary",
    "coverage_latex",
    "CountryIndices",
    "CountryClusterer",
    "cluster_all_indices",
    "cluster_countries_from_matrix",
    "cluster_countries_from_membership_table",
    "compute_cluster_redundancy",
    "compute_correlation_redundancy",
    "correlation_redundant_pairs_df",
    "kept_and_dropped_direct",
    "redundant_pairs_and_dfs",
    "MODE_LATEST_FULL_YEAR_PER_COUNTRY",
    "STANDARD_COLUMNS",
    "resolve",
    "short_name",
    "standardize_countries",
    "ResolvedCountry",
    "get_similarity_matrices",
    "get_membership_vectors",
]
