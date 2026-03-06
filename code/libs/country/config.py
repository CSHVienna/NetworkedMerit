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

COUNTRY_INDICES = [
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
        "description": "EIU expert index 0–10: electoral pluralism, civil liberties, participation, democratic culture, functioning government. Higher = more democratic.",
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
        "description": "V-Dem-based: extent to which laws are applied equally and state institutions are bound by law. Higher = stronger rule of law.",
    },
    {
        "name": "human_development_index",
        "path": "our_world_in_data/human-development-index/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Human Development Index"},
        "index_name": "Human Development Index (OWID)",
        "index_code_prefix": "owid",
        "code": "human_development_index",
        "drop_if_code_empty": True,
        "description": "UNDP composite: health (life expectancy), education (schooling), GNI per capita. Scale 0–1; higher = higher human development.",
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
        "description": "Freedom of journalists and media to report; five dimensions (political, legal, economic, sociocultural, safety). Higher = more press freedom.",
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
        "description": "Composite score of conservative laws and policies by country. Higher = more conservative.",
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
            {"col": "pdi", "index_name": "Power Distance Index", "code": "pdi", "description": "Degree to which less powerful accept unequal power distribution. Scale 0–100."},
            {"col": "idv", "index_name": "Individualism", "code": "idv", "description": "Prioritization of individual goals vs group needs. Scale 0–100."},
            {"col": "mas", "index_name": "Masculinity", "code": "mas", "description": "Competitiveness and material success vs cooperation and quality of life. Scale 0–100."},
            {"col": "uai", "index_name": "Uncertainty Avoidance", "code": "uai", "description": "Tolerance for ambiguity; preference for clear rules vs comfort with change. Scale 0–100."},
            {"col": "ltowvs", "index_name": "Long Term Orientation", "code": "ltowvs", "description": "Long-term vs short-term orientation; tradition vs modern approaches. Scale 0–100."},
            {"col": "ivr", "index_name": "Indulgence", "code": "ivr", "description": "Indulgence vs restraint; immediate enjoyment vs delayed gratification. Scale 0–100."},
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
            {"col": "Quality of Life Index", "index_name": "Quality of Life Index", "code": "quality_of_life_index", "description": "Weighted combination of purchasing power, safety, health, cost of living, pollution, climate. Higher = better."},
            {"col": "Purchasing Power Index", "index_name": "Purchasing Power Index", "code": "purchasing_power_index", "description": "Relative purchasing power; higher = more goods per unit of money."},
            {"col": "Safety Index", "index_name": "Safety Index", "code": "safety_index", "description": "User-survey-based perception of crime and safety. Higher = safer."},
            {"col": "Health Care Index", "index_name": "Health Care Index", "code": "health_care_index", "description": "User-survey-based; quality, speed, equipment, cost. Higher = better."},
            {"col": "Cost of Living Index", "index_name": "Cost of Living Index", "code": "cost_of_living_index", "description": "Relative to New York City (100). Higher = more expensive."},
            {"col": "Property Price to Income Ratio", "index_name": "Property Price to Income Ratio", "code": "property_price_to_income_ratio", "description": "House price to income ratio. Lower = more affordable."},
            {"col": "Traffic Commute Time Index", "index_name": "Traffic Commute Time Index", "code": "traffic_commute_time_index", "description": "Commute time burden. Lower = better."},
            {"col": "Pollution Index", "index_name": "Pollution Index", "code": "pollution_index", "description": "Pollution level from user and data inputs. Lower = cleaner."},
            {"col": "Climate Index", "index_name": "Climate Index", "code": "climate_index", "description": "Climate favorability. Higher = better."},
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
            {"col": "Total", "index_name": "Total Diversity", "code": "total_diversity", "description": "Combined diversity across racial, linguistic, and religious dimensions. Higher = more diverse."},
            {"col": "Racial Diversity", "index_name": "Racial Diversity", "code": "racial_diversity", "description": "Diversity of racial/ethnic composition. Higher = more diverse."},
            {"col": "Lingustic Diversity", "index_name": "Linguistic Diversity", "code": "linguistic_diversity", "description": "Diversity of languages spoken. Higher = more diverse."},
            {"col": "Religious Diversity", "index_name": "Religious Diversity", "code": "religious_diversity", "description": "Diversity of religious affiliations. Higher = more diverse."},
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
            {"row": 4, "index_name": "Overall Rule of Law", "code": "overall_rule_of_law", "description": "Aggregate rule of law score across eight factors. Higher = stronger."},
            {"row": 6, "index_name": "Constraints on Government Powers", "code": "constraints_on_government_powers", "description": "Extent to which government is bound by law and held accountable; includes free press."},
            {"row": 13, "index_name": "Absence of Corruption", "code": "absence_of_corruption", "description": "Lack of bribery and misuse of public resources in executive, judiciary, police, legislature."},
            {"row": 18, "index_name": "Open Government", "code": "open_government", "description": "Government shares information and fosters citizen participation in policy."},
            {"row": 23, "index_name": "Fundamental Rights", "code": "fundamental_rights", "description": "Respect for core human rights under international law."},
            {"row": 32, "index_name": "Order and Security", "code": "order_and_security", "description": "How well society ensures security of persons and property."},
            {"row": 36, "index_name": "Regulatory Enforcement", "code": "regulatory_enforcement", "description": "Fair and effective implementation and enforcement of regulations."},
            {"row": 42, "index_name": "Civil Justice", "code": "civil_justice", "description": "Access to and quality of civil courts and dispute resolution."},
            {"row": 50, "index_name": "Criminal Justice", "code": "criminal_justice", "description": "Effectiveness of criminal justice system: police, courts, prisons."},
        ],
        "year": 2025,
    },

    # ----- Transparency (T-Index scores sheet: wide, country per row; tindex_total, tindex_fulfillment) -----
    {
        "name": "transparency",
        "path": "corruption_data/transparency/*.xlsx",
        "parser": "xlsx",
        "format": "wide",
        "xlsx_sheet": "T-Index scores",
        "index_code_prefix": "datahub",
        "columns": {"country": "Countryname", 'year': 'Year'},
        "value_columns": [
            {"col": "df_totalscore", "index_name": "Transparency Index (total score de facto)", "code": "tindex_facto", "description": "De facto transparency score based on public information availability."},
            {"col": "dj_total score", "index_name": "Transparency Index (total score de jure)", "code": "tindex_jure", "description": "De jure transparency score based on public information availability."},
            {"col": "tindex_total", "index_name": "Transparency Index (total f+j)", "code": "tindex_total", "description": "Total transparency score based on de facto and de jure scores."},
        ],
        "year": 2024,
    },

]


def get_country_indices() -> list[dict[str, Any]]:
    """Return source definitions (for use by loaders)."""
    return list(COUNTRY_INDICES)


# ---------------------------------------------------------------------------
# Similarity / distance matrices (metadata only, not loaded into indices)
# ---------------------------------------------------------------------------

SIMILARITY_MATRICES: list[dict[str, Any]] = [
    {
        "code": "country_food_similarity_matrix",
        "name": "Country Food Similarity Index",
        "path": "jeff_jones/Final_CFSI_Matrix.xlsx",
        "parser": "xlsx",
        "kind": "distance_matrix",
        "description": "Pairwise distance matrix of food-supply similarity between countries. Based on composition of food supplies. Lower value = more similar food supplies.",
        "source": "Jeff M. Jones - Country Food Similarity Index Distance Matrix",
        "notes": "Square matrix; first row and first column are country names. Values are pairwise distances.",
        "xlsx_header_row": 1,
        "xlsx_metric_column": 0,
        "author": "Jeff M. Jones",
    },
    {
        "code": "country_similarity_matrix",
        "name": "Country Similarity Index",
        "path": "jeff_jones/country-similarity-distance-matrix.csv",
        "parser": "csv",
        "csv_sep": ",",
        "kind": "distance_matrix",
        "description": "Pairwise distance matrix of overall country similarity (demographics, culture, politics, etc.). Lower value = more similar countries.",
        "source": "Jeff M. Jones - Country Similarity Index Distance Matrix",
        "notes": "Square matrix; first row and first column are country names. Values are pairwise distances.",
        "author": "Jeff M. Jones",
    },
]


def get_similarity_matrices() -> list[dict[str, Any]]:
    """
    Return similarity / distance matrix metadata.

    These entries describe precomputed country×country matrices that are not
    ingested into the main country_indices table, but can be used for
    clustering or analysis based on pairwise distances/similarities.
    """
    return list(SIMILARITY_MATRICES)
