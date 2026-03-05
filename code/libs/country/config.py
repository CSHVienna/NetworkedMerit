"""
Configuration for country index data sources.

Each source defines: path glob under data/external/country_indices, parser (csv/xlsx),
column mapping, and format (long = one value column, wide = multiple value columns).
"""

from pathlib import Path
from typing import Any

# Base path for indices (relative to project root or overridable)
DEFAULT_BASE_PATH = Path(__file__).resolve().parents[2] / "data" / "external" / "country_indices"


def _base_path() -> Path:
    """Resolve base path: prefer env or default."""
    import os
    env = os.environ.get("COUNTRY_INDICES_PATH")
    if env:
        return Path(env)
    # From code/libs/country/config.py -> project root = parents[3]
    return Path(__file__).resolve().parents[3] / "data" / "external" / "country_indices"


def get_base_path() -> Path:
    return _base_path()


# ---------------------------------------------------------------------------
# Source definitions
# Keys: name, path (glob relative to base), parser, format, columns, optional filters
# ---------------------------------------------------------------------------

SOURCES = [
    # ----- Our World in Data (long, Entity/Code/Year/value) -----
    {
        "name": "democracy_index_eiu",
        "path": "our_world_in_data/democracy-index-eiu/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Democracy Index"},
        "index_name": "Democracy Index (OWID)",
        "index_code_prefix": "eiu",
        "code": "democracy_index",
        "drop_if_code_empty": True,
    },
    {
        "name": "rule_of_law_owid",
        "path": "our_world_in_data/rule-of-law-index/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Rule of Law index"},
        "index_name": "Rule of Law (OWID)",
        "index_code_prefix": "owid",
        "code": "rule_of_law",
        "drop_if_code_empty": True,
    },

    # ----- Press freedom (semicolon CSV, Score 2025, Country_EN, Year) -----
    {
        "name": "press_freedom",
        "path": "corruption_data/press/*.csv",
        "parser": "csv",
        "csv_sep": ";",
        "format": "long",
        "columns": {"country": "Country_EN", "year": "Year (N)", "value": "Score 2025"},
        "index_name": "Press Freedom Index",
        "index_code_prefix": "datahub",
        "code": "press_freedom_index",
        "value_decimal_comma": True,
    },

    # ----- Transparency (if present: same structure as press or custom) -----
    {
        "name": "transparency",
        "path": "corruption_data/transparency/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Country", "year": "Year", "value": "Score"},
        "index_name": "Transparency Index",
        "index_code_prefix": "datahub",
        "code": "transparency_index",
    },

    # ----- Jeff Jones: conservative (single value) -----
    {
        "name": "conservative_index",
        "path": "jeff_jones/conservative_index.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Country", "value": "Total Score"},
        "index_name": "Conservative Index",
        "index_code_prefix": "jj",
        "code": "conservative_index",
        "year": 2024,
    },
    
    # SPECIAL CASES:

    # ----- Cultural (Hofstede: wide, semicolon, no year) -----
    # value_columns: list of {col, index_name, code} → index_code = index_code_prefix + "_" + code
    {
        "name": "cultural_hofstede",
        "path": "cultural_index/*.csv",
        "parser": "csv",
        "csv_sep": ";",
        "format": "wide",
        "columns": {"country": "country"},
        "index_code_prefix": "hofstede",
        "value_columns": [
            {"col": "pdi", "index_name": "Power Distance Index", "code": "pdi"},
            {"col": "idv", "index_name": "Individualism", "code": "idv"},
            {"col": "mas", "index_name": "Masculinity", "code": "mas"},
            {"col": "uai", "index_name": "Uncertainty Avoidance", "code": "uai"},
            {"col": "ltowvs", "index_name": "Long Term Orientation", "code": "ltowvs"},
            {"col": "ivr", "index_name": "Indulgence", "code": "ivr"},
        ],
        "year": 2015,
    },

    # ----- Numbeo (wide, single year; multiple index columns) -----
    {
        "name": "numbeo",
        "path": "numbeo/*.csv",
        "parser": "csv",
        "format": "wide",
        "columns": {"country": "Country"},
        "index_code_prefix": "numbeo",
        "value_columns": [
            {"col": "Quality of Life Index", "index_name": "Quality of Life Index", "code": "quality_of_life_index"},
            {"col": "Purchasing Power Index", "index_name": "Purchasing Power Index", "code": "purchasing_power_index"},
            {"col": "Safety Index", "index_name": "Safety Index", "code": "safety_index"},
            {"col": "Health Care Index", "index_name": "Health Care Index", "code": "health_care_index"},
            {"col": "Cost of Living Index", "index_name": "Cost of Living Index", "code": "cost_of_living_index"},
            {"col": "Property Price to Income Ratio", "index_name": "Property Price to Income Ratio", "code": "property_price_to_income_ratio"},
            {"col": "Traffic Commute Time Index", "index_name": "Traffic Commute Time Index", "code": "traffic_commute_time_index"},
            {"col": "Pollution Index", "index_name": "Pollution Index", "code": "pollution_index"},
            {"col": "Climate Index", "index_name": "Climate Index", "code": "climate_index"},
        ],
        "year": 2024,
    },

    # ----- Jeff Jones: population_diversity (wide) -----
    {
        "name": "population_diversity",
        "path": "jeff_jones/population_diversity_index.csv",
        "parser": "csv",
        "format": "wide",
        "columns": {"country": "Place"},
        "index_code_prefix": "jj",
        "value_columns": [
            {"col": "Total", "index_name": "Total Diversity", "code": "total_diversity"},
            {"col": "Racial Diversity", "index_name": "Racial Diversity", "code": "racial_diversity"},
            {"col": "Lingustic Diversity", "index_name": "Linguistic Diversity", "code": "linguistic_diversity"},
            {"col": "Religious Diversity", "index_name": "Religious Diversity", "code": "religious_diversity"},
        ],
        "year": 2024,
    },

    # ----- WJP Rule of Law (Excel: countries in row 1 from col B; metrics at fixed rows) -----
    # xlsx_metrics: list of {row, index_name, code} → index_code = index_code_prefix + "_" + code
    {
        "name": "wjp_rule_of_law",
        "path": "WJP_rule_of_law_index/*.xlsx",
        "parser": "xlsx",
        "format": "xlsx_transposed",
        "xlsx_sheet": "WJP ROL Index 2025 Scores",
        "xlsx_header_row": 0,
        "xlsx_metric_column": 0,
        "index_code_prefix": "wjp_rol",
        "xlsx_metrics": [
            {"row": 4, "index_name": "Overall Rule of Law", "code": "overall_rule_of_law"},
            {"row": 6, "index_name": "Constraints on Government Powers", "code": "constraints_on_government_powers"},
            {"row": 13, "index_name": "Absence of Corruption", "code": "absence_of_corruption"},
            {"row": 18, "index_name": "Open Government", "code": "open_government"},
            {"row": 23, "index_name": "Fundamental Rights", "code": "fundamental_rights"},
            {"row": 32, "index_name": "Order and Security", "code": "order_and_security"},
            {"row": 36, "index_name": "Regulatory Enforcement", "code": "regulatory_enforcement"},
            {"row": 42, "index_name": "Civil Justice", "code": "civil_justice"},
            {"row": 50, "index_name": "Criminal Justice", "code": "criminal_justice"},
        ],
        "year": 2025,
    },
]


def get_sources() -> list[dict[str, Any]]:
    """Return source definitions (for use by loaders)."""
    return list(SOURCES)
