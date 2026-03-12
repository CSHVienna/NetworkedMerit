"""Standard schema and constants for country indices."""

# Output columns: original from source + standardized
STANDARD_COLUMNS = (
    "country_original",
    "country_code_original",
    "country_name",
    "country_code",
    "country_id",
    "is_country",
    "index_name",
    "index_code",
    "index_value",
    "year",
)

# Mode for aggregation
MODE_ALL_YEARS = "all_years"             # Only indices with multiple years (timeseries)
MODE_LATEST_AVAILABLE = "latest_available"  # All indices, latest available value per country (years may differ across countries)
MODE_LATEST_YEAR = "latest_year"         # All indices, data from the single latest year only (same year for all countries per index)
