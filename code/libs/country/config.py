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

def _hci_plus_value_columns() -> list[dict[str, str]]:
    """Generate value_columns for all HCI+ metric columns (17 groups × 3 gender variants)."""
    groups = [
        ("hcip", "HCI+ Total Score",
         "Total Human Capital Index Plus score; sum of health, education, and OTJ components."),
        ("hcip_health_component", "HCI+ Health Component",
         "Health pillar: productivity effects of survival and childhood growth."),
        ("hcip_schooling_component", "HCI+ Education Component",
         "Education pillar: human capital from formal schooling."),
        ("hcip_work_component", "HCI+ On-the-Job Learning Component",
         "OTJ pillar: human capital from work experience after age 18."),
        ("surv_15to60", "Adult Survival Rate (15-60)",
         "Probability of surviving from age 15 to age 60."),
        ("nostu", "Not Stunted (under 5)",
         "Probability of not being stunted for children under 5."),
        ("eys_pp", "Expected Years Pre-Primary Schooling",
         "Expected years of pre-primary schooling."),
        ("hlo", "Harmonized Learning Outcomes",
         "Harmonized learning outcomes score (200-625 scale)."),
        ("eys", "Expected Years of Schooling",
         "Expected years of primary + secondary schooling."),
        ("lays", "Learning-Adjusted Years of Schooling",
         "Learning-adjusted years of schooling."),
        ("ter_ya", "Tertiary Completion Rate",
         "Fraction completing tertiary education."),
        ("lfp_ya", "Labor Force Participation (Youth 18-24)",
         "Labor force participation rate for youth aged 18-24."),
        ("emp_ya", "Employment Rate (Youth 18-24)",
         "Employment rate for youth aged 18-24."),
        ("shr_wemp_ya", "Share Wage Employment (Youth 18-24)",
         "Share in wage employment for youth aged 18-24."),
        ("lfp_wa", "Labor Force Participation (Working Age 25-64)",
         "Labor force participation rate for working age 25-64."),
        ("emp_wa", "Employment Rate (Working Age 25-64)",
         "Employment rate for working age 25-64."),
        ("shr_wemp_wa", "Share Wage Employment (Working Age 25-64)",
         "Share in wage employment for working age 25-64."),
    ]
    suffixes = [("_mf", " (Total)"), ("_m", " (Male)"), ("_f", " (Female)")]
    cols: list[dict[str, str]] = []
    for base, name, desc in groups:
        for sfx, label in suffixes:
            cols.append({
                "col": f"{base}{sfx}",
                "index_name": f"{name}{label}",
                "code": f"{base}{sfx}",
                "description": f"{desc}{label}",
            })
    return cols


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
    {
        "name": "trust_in_others",
        "path": "our_world_in_data/self-reported-trust-attitudes/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Trust in others"},
        "index_name": "Trust in Others (OWID)",
        "index_code_prefix": "owid",
        "code": "trust_in_others",
        "drop_if_code_empty": True,
        "description": "World Values Survey: share of respondents agreeing 'most people can be trusted' (%). Higher = more interpersonal trust.",
    },
    {
        "name": "academic_freedom_index",
        "path": "our_world_in_data/academic-freedom-index/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Academic Freedom Index"},
        "index_name": "Academic Freedom Index (OWID)",
        "index_code_prefix": "owid",
        "code": "academic_freedom_index",
        "drop_if_code_empty": True,
        "description": "V-Dem expert index 0–1: extent to which academics can research, teach, publish, and express opinions without interference, and universities exercise institutional autonomy. Higher = more free.",
    },
    {
        "name": "democratic_culture_index",
        "path": "our_world_in_data/democratic-culture-index-eiu/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Democratic Culture Index"},
        "index_name": "Democratic Culture Index (OWID)",
        "index_code_prefix": "owid",
        "code": "democratic_culture_index",
        "drop_if_code_empty": True,
        "description": "EIU expert index 0–10: extent to which citizens prefer democracy over other political systems. Higher = stronger preference for democracy.",
    },
    {
        "name": "egalitarian_democracy_index",
        "path": "our_world_in_data/egalitarian-democracy-index-vdem/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Egalitarian Democracy Index"},
        "index_name": "Egalitarian Democracy Index (OWID)",
        "index_code_prefix": "owid",
        "code": "egalitarian_democracy_index",
        "drop_if_code_empty": True,
        "description": "V-Dem expert index 0–1: extent of suffrage, electoral freedom, freedoms of association and expression, and equal protection of rights, access to power, and distribution of resources. Higher = more democratic.",
    },
    {
        "name": "equal_access_to_power_index",
        "path": "our_world_in_data/equal-access-to-power-index/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Equal Access to Power Index"},
        "index_name": "Equal Access to Power Index (OWID)",
        "index_code_prefix": "owid",
        "code": "equal_access_to_power_index",
        "drop_if_code_empty": True,
        "description": "V-Dem expert index 0–1: extent to which all social groups can influence and participate in policy-making, across socioeconomic position, social group, and gender. Higher = more equal access.",
    },
    {
        "name": "female_male_lfp_ratio",
        "path": "our_world_in_data/ratio-of-female-to-male-labor-force-participation-rates-ilo-wdi/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Ratio of female to male labor force participation rate"},
        "index_name": "Ratio of Female to Male Labor Force Participation (OWID)",
        "index_code_prefix": "owid",
        "code": "female_male_lfp_ratio",
        "drop_if_code_empty": True,
        "description": "ILO modelled estimate: female labor force participation rate divided by male rate (%), for working-age population (15+). Higher = more gender equality in labor participation.",
    },
    {
        "name": "political_centralization_index",
        "path": "our_world_in_data/political-centralization-index/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Centralization of Political Power Index"},
        "index_name": "Centralization of Political Power Index (OWID)",
        "index_code_prefix": "owid",
        "code": "political_centralization_index",
        "drop_if_code_empty": True,
        "description": "V-Dem presidentialism index 0–1: extent to which the executive is unconstrained by legislature, judiciary, electoral management body, and other oversight bodies. Higher = more centralized power.",
    },
    {
        "name": "labor_productivity_per_hour",
        "path": "our_world_in_data/labor-productivity-per-hour-pennworldtable/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Productivity: output per hour worked"},
        "index_name": "Labor Productivity per Hour (OWID)",
        "index_code_prefix": "owid",
        "code": "labor_productivity_per_hour",
        "drop_if_code_empty": True,
        "description": "Penn World Table: GDP divided by total hours worked, adjusted for inflation and PPP. Expressed in international-$ at 2021 prices per hour. Higher = more productive.",
    },
    {
        "name": "annual_working_hours",
        "path": "our_world_in_data/annual-working-hours-per-worker/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Working hours per worker"},
        "index_name": "Annual Working Hours per Worker (OWID)",
        "index_code_prefix": "owid",
        "code": "annual_working_hours",
        "drop_if_code_empty": True,
        "description": "Average annual hours worked per worker. Pre-1950: full-time production workers (Huberman–Minns); from 1950: all employees from national accounts (Penn World Table). Higher = more hours worked per year.",
    },
    {
        "name": "gender_development_index",
        "path": "our_world_in_data/gender-development-index/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Gender Development Index"},
        "index_name": "Gender Development Index (OWID)",
        "index_code_prefix": "owid",
        "code": "gender_development_index",
        "drop_if_code_empty": True,
        "description": "UNDP ratio of female to male HDI: measures gender inequalities in health, education, and living standards. Values near 1 = gender parity; below 1 = male advantage; above 1 = female advantage.",
    },
    {
        "name": "inequality_adjusted_hdi",
        "path": "our_world_in_data/inequality-adjusted-human-development-index/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Inequality-adjusted Human Development Index"},
        "index_name": "Inequality-adjusted Human Development Index (OWID)",
        "index_code_prefix": "owid",
        "code": "inequality_adjusted_hdi",
        "drop_if_code_empty": True,
        "description": "UNDP HDI adjusted for inequality in health, education, and income. Scale 0–1; higher = more equal and developed. The gap between HDI and IHDI reflects the cost of inequality.",
    },
    {
        "name": "citizen_support_for_democracy",
        "path": "our_world_in_data/citizen-support-for-democracy/*.csv",
        "parser": "csv",
        "format": "long",
        "columns": {"country": "Entity", "code": "Code", "year": "Year", "value": "Citizen support for democracy"},
        "index_name": "Citizen Support for Democracy (OWID)",
        "index_code_prefix": "owid",
        "code": "citizen_support_for_democracy",
        "drop_if_code_empty": True,
        "description": "Claassen (2022) survey-based index: average extent to which citizens support democratic systems and reject autocratic alternatives, from 1,000+ nationally-representative surveys. Positive scores = above-average support.",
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

    # ----- GLOBE Phase 2 (2004): Leadership scales — row 1 = headers, col B = Country Name, C–AC = indices -----
    {
        "name": "leadership",
        "path": "GLOBE/GLOBE-Phase-2-Aggregated-Leadership-Data.xls",
        "parser": "xlsx",
        "format": "wide",
        "columns": {"country": "Country Name"},
        "index_code_prefix": "globe",
        "value_columns": [
            {"col": "Performance Oriented", "index_name": "Performance Oriented", "code": "performance_oriented", "description": "Primary dimension: emphasis on high performance and excellence."},
            {"col": "Autocratic", "index_name": "Autocratic", "code": "autocratic", "description": "Primary dimension (reverse scored): degree to which leaders make decisions without involving others."},
            {"col": "Modesty", "index_name": "Modesty", "code": "modesty", "description": "Primary dimension: humble, self-effacing leadership; part of humane-oriented."},
            {"col": "Charismatic 3: Self-sacrifice", "index_name": "Charismatic 3: Self-sacrifice", "code": "charismatic_3_self_sacrifice", "description": "Primary dimension: willingness to sacrifice for the collective; part of charismatic/value-based."},
            {"col": "Team 1: Collaborative Team Orientation", "index_name": "Team 1: Collaborative Team Orientation", "code": "team_1_collaborative_team_orientation", "description": "Primary dimension: fosters collaboration and shared purpose; part of team-oriented."},
            {"col": "Decisive", "index_name": "Decisive", "code": "decisive", "description": "Primary dimension: able to make decisions firmly and quickly; part of charismatic/value-based."},
            {"col": "Diplomatic", "index_name": "Diplomatic", "code": "diplomatic", "description": "Primary dimension: tactful, skilled in handling relations; part of team-oriented."},
            {"col": "Face-saver", "index_name": "Face-saver", "code": "face_saver", "description": "Primary dimension: ensures safety and security through face saving; part of self-protective."},
            {"col": "Charismatic 1: Visionary", "index_name": "Charismatic 1: Visionary", "code": "charismatic_1_visionary", "description": "Primary dimension: foresight and vision; part of charismatic/value-based."},
            {"col": "Humane-oriented", "index_name": "Humane-oriented", "code": "humane_oriented", "description": "Global dimension: supportive, considerate leadership; compassion and generosity."},
            {"col": "Integrity", "index_name": "Integrity", "code": "integrity", "description": "Primary dimension: honest, trustworthy; part of charismatic/value-based."},
            {"col": 'Bureaucratic, Originally Labeled "Procedural"', "index_name": "Bureaucratic, Originally Labeled Procedural", "code": "bureaucratic_procedural", "description": "Primary dimension: emphasis on rules and procedures; part of self-protective."},
            {"col": "Administratively Competent", "index_name": "Administratively Competent", "code": "administratively_competent", "description": "Primary dimension: effective at organizing and managing; part of team-oriented."},
            {"col": "Self-centred", "index_name": "Self-centred", "code": "self_centred", "description": "Primary dimension (reverse scored): focused on self over group; part of self-protective."},
            {"col": "Autonomous", "index_name": "Autonomous", "code": "autonomous", "description": "Global dimension: independent, individualistic leadership attributes."},
            {"col": "Status Conscious", "index_name": "Status Conscious", "code": "status_conscious", "description": "Primary dimension: awareness and use of status; part of self-protective."},
            {"col": "Charismatic 2: Inspirational", "index_name": "Charismatic 2: Inspirational", "code": "charismatic_2_inspirational", "description": "Primary dimension: inspires and motivates others; part of charismatic/value-based."},
            {"col": "Malevolent", "index_name": "Malevolent", "code": "malevolent", "description": "Primary dimension (reverse scored): vindictive, cruel; part of team-oriented."},
            {"col": "Team 2: Team Integrator", "index_name": "Team 2: Team Integrator", "code": "team_2_team_integrator", "description": "Primary dimension: unifies team members and goals; part of team-oriented."},
            {"col": 'Internally Competitive, Originally Labeled "Conflict Inducer"', "index_name": "Internally Competitive, Originally Labeled Conflict Inducer", "code": "internally_competitive_conflict_inducer", "description": "Primary dimension: induces conflict or competition within group; part of self-protective."},
            {"col": "Participative", "index_name": "Participative", "code": "participative", "description": "Primary dimension: involves others in decisions; part of participative global dimension."},
            {"col": "Charismatic/Value-based Global Leadership Dimension", "index_name": "Charismatic/Value-based Global Leadership Dimension", "code": "charismatic_value_based_global", "description": "Global CLT dimension: inspires, motivates, high performance from core values; visionary, inspirational, self-sacrifice, integrity, decisive, performance oriented."},
            {"col": "Team-Oriented Global Leadership Dimension", "index_name": "Team-Oriented Global Leadership Dimension", "code": "team_oriented_global", "description": "Global CLT dimension: team building, common purpose; collaborative, integrator, diplomatic, malevolent (reverse), administratively competent."},
            {"col": "Self-Protective Global Leadership Dimension", "index_name": "Self-Protective Global Leadership Dimension", "code": "self_protective_global", "description": "Global CLT dimension: safety and security through status and face saving; self-centered, status conscious, conflict inducer, face saver, procedural."},
            {"col": "Participative Global Leadership Dimension", "index_name": "Participative Global Leadership Dimension", "code": "participative_global", "description": "Global CLT dimension: involves others in making and implementing decisions; nonparticipative and autocratic (reverse scored)."},
            {"col": "Humane-Oriented Global Leadership Dimension", "index_name": "Humane-Oriented Global Leadership Dimension", "code": "humane_oriented_global", "description": "Global CLT dimension: supportive, considerate; modesty and humane orientation."},
            {"col": "Autonomous Global Leadership Dimension", "index_name": "Autonomous Global Leadership Dimension", "code": "autonomous_global", "description": "Global CLT dimension: independent, individualistic leadership attributes."},
        ],
        "year": 2004,
        "description": "Culturally endorsed leadership theory (CLT): 21 primary and 6 global dimensions. Leadership is the ability of an individual to influence, motivate, and enable others to contribute toward the effectiveness and success of the organizations of which they are members (House et al, 2004). We extended the concept of implicit leadership theory (Lord & Maher, 1991) to the level of national culture and hypothesized that members of different societies may have differing expectations from their leaders, influenced by their cultural values. Phase 2 aggregated societal-level data.",
    },
    # ----- GLOBE Phase 2 (2004): Societal culture — row 1 = headers, col B = Country Name, C–T = indices -----
    {
        "name": "societal_culture",
        "path": "GLOBE/GLOBE-Phase-2-Aggregated-Societal-Culture-Data.xls",
        "parser": "xlsx",
        "format": "wide",
        "columns": {"country": "Country Name"},
        "index_code_prefix": "globe",
        "value_columns": [
            {"col": "Uncertainty Avoidance Societal Practices", "index_name": "Uncertainty Avoidance Societal Practices", "code": "uncertainty_avoidance_societal_practices", "description": "Extent to which a society relies on norms, rules, and procedures to alleviate unpredictability (current practices)."},
            {"col": "Future Orientation Societal Practices", "index_name": "Future Orientation Societal Practices", "code": "future_orientation_societal_practices", "description": "Extent to which individuals engage in future-oriented behaviors: planning, investing, delaying gratification (current practices)."},
            {"col": "Power Distance Societal Practices", "index_name": "Power Distance Societal Practices", "code": "power_distance_societal_practices", "description": "Extent to which the community accepts and endorses authority, power differences, and status privileges (current practices)."},
            {"col": "Collectivism I Societal Practices (Institutional Collectivism)", "index_name": "Collectivism I Societal Practices (Institutional Collectivism)", "code": "collectivism_i_societal_practices", "description": "Degree to which institutional practices encourage collective distribution of resources and collective action (current practices)."},
            {"col": "Humane Orientation Societal Practices", "index_name": "Humane Orientation Societal Practices", "code": "humane_orientation_societal_practices", "description": "Degree to which a collective encourages and rewards fairness, altruism, generosity, caring, kindness (current practices)."},
            {"col": "Performance Orientation Societal Practices", "index_name": "Performance Orientation Societal Practices", "code": "performance_orientation_societal_practices", "description": "Degree to which a collective encourages and rewards group members for performance improvement and excellence (current practices)."},
            {"col": "Collectivism II Societal Practices (In-group Collectivism)", "index_name": "Collectivism II Societal Practices (In-group Collectivism)", "code": "collectivism_ii_societal_practices", "description": "Degree to which individuals express pride, loyalty, cohesiveness in organizations or families (current practices)."},
            {"col": "Gender Egalitarianism Societal Practices", "index_name": "Gender Egalitarianism Societal Practices", "code": "gender_egalitarianism_societal_practices", "description": "Degree to which a collective minimizes gender inequality (current practices)."},
            {"col": "Assertiveness Societal Practices", "index_name": "Assertiveness Societal Practices", "code": "assertiveness_societal_practices", "description": "Degree to which individuals are assertive, confrontational, and aggressive in relationships (current practices)."},
            {"col": "Uncertainty Avoidance Societal Values", "index_name": "Uncertainty Avoidance Societal Values", "code": "uncertainty_avoidance_societal_values", "description": "Extent to which a society should rely on norms, rules, and procedures to alleviate unpredictability (values)."},
            {"col": "Future Orientation Societal Values", "index_name": "Future Orientation Societal Values", "code": "future_orientation_societal_values", "description": "Extent to which individuals should engage in future-oriented behaviors (values)."},
            {"col": "Power Distance Societal Values", "index_name": "Power Distance Societal Values", "code": "power_distance_societal_values", "description": "Extent to which the community accepts and endorses authority, power differences, and status privileges (values)."},
            {"col": "Collectivism I Societal Values (Institutional Collectivism)", "index_name": "Collectivism I Societal Values (Institutional Collectivism)", "code": "collectivism_i_societal_values", "description": "Degree to which institutional practices should encourage collective distribution of resources and collective action (values)."},
            {"col": "Human Orientation Societal Values", "index_name": "Human Orientation Societal Values", "code": "human_orientation_societal_values", "description": "Degree to which a collective should encourage and reward fairness, altruism, generosity, caring, kindness (values)."},
            {"col": "Performance Orientation Societal Values", "index_name": "Performance Orientation Societal Values", "code": "performance_orientation_societal_values", "description": "Degree to which a collective should encourage and reward group members for performance improvement and excellence (values)."},
            {"col": "Collectivism II Societal Values (In-group Collectivism)", "index_name": "Collectivism II Societal Values (In-group Collectivism)", "code": "collectivism_ii_societal_values", "description": "Degree to which individuals should express pride, loyalty, cohesiveness in organizations or families (values)."},
            {"col": "Gender Egalitarianism Societal Values", "index_name": "Gender Egalitarianism Societal Values", "code": "gender_egalitarianism_societal_values", "description": "Degree to which a collective should minimize gender inequality (values)."},
            {"col": "Assertiveness Societal Values", "index_name": "Assertiveness Societal Values", "code": "assertiveness_societal_values", "description": "Degree to which individuals should be assertive, confrontational, and aggressive in relationships (values)."},
        ],
        "year": 2004,
        "description": "Nine societal culture dimensions: societal practices (as is) and societal values (should be). Shared motives, values, beliefs, identities, and interpretations or meanings of significant events that result from common experiences of members of collectives that are transmitted across generations. Phase 2 aggregated data.",
    },

    # ----- World Bank: Human Capital Index Plus (wide CSV, multi-year panel) -----
    {
        "name": "hci_plus",
        "path": "world_bank/hci/hci_plus_index_panel.csv",
        "parser": "csv",
        "format": "wide",
        "year": 2025,
        "columns": {"country": "wbcountryname", "code": "iso3c", "year": "year"},
        "index_code_prefix": "wb_hci",
        "value_columns": _hci_plus_value_columns(),
        "description": "World Bank HCI+ composite of health, education, and on-the-job learning; higher = more expected lifetime productivity.",
    },

    # ----- World Bank: Research and development expenditure (% of GDP) -----
    {
        "name": "research_development_expenditure",
        "path": "world_bank/research_development_expenditure/API_*.csv",
        "parser": "csv",
        "format": "wide_years",
        "csv_skiprows": 4,
        "columns": {"country": "Country Name", "code": "Country Code"},
        "year": 2023,
        "index_name": "Research and Development Expenditure (% of GDP)",
        "index_code_prefix": "wb",
        "code": "rd_expenditure_pct_gdp",
        "description": "Gross domestic expenditures on R&D as % of GDP, covering business, government, higher education, and non-profit sectors.",
    },

    # ----- WVS/EVS: Inglehart-Welzel World Cultural Map (wide, 4 value columns) -----
    {
        "name": "inglehart_welzel",
        "path": "wvs_evs/F00016619-CulturalMapFinalEVSWVS_2023_latest_clean_augmented.csv",
        "parser": "csv",
        "format": "wide",
        "columns": {"country": "country_name", "code": "iso3", "year":"year"},
        "index_code_prefix": "wvs",
        "value_columns": [
            {"col": "surv_selfexp", "index_name": "Survival vs. Self-Expression Values", "code": "survival_vs_selfexpression", "description": "Inglehart-Welzel cultural map X-axis (EVS/WVS 2023 release): negative = Survival values (economic/physical security, conformity), positive = Self-Expression values (autonomy, well-being, tolerance). Range approx. −2.2 to +3.1."},
            {"col": "trad_secular", "index_name": "Traditional vs. Secular-Rational Values", "code": "traditional_vs_secular", "description": "Inglehart-Welzel cultural map Y-axis (EVS/WVS 2023 release): negative = Traditional values (religion, authority, national pride), positive = Secular-Rational values (rational/bureaucratic authority, post-materialist norms). Range approx. −2.2 to +1.6."},            
            {"col": "welzel_secular", "index_name": "Welzel Secular Values", "code": "welzel_secular_values", "description": "Welzel's overall Secular Values index (WVS/EVS variable Y010, SACSECVAL): emphasis on secular over sacred orientations, combining defiance of authority, disbelief in religion, relativism and skepticism. Scale 0–1; higher = more secular. Observed range approx. 0.10 to 0.57."},
            {"col": "welzel_emancipative", "index_name": "Welzel Emancipative Values", "code": "welzel_emancipative_values", "description": "Welzel's Emancipative Values index (WVS/EVS variable Y020, RESEMAVAL): emphasis on freedom of choice and equality of opportunities, combining autonomy, equality, choice and voice. Scale 0–1; higher = more emancipative. Observed range approx. 0.22 to 0.74."},
        ],
        "year": 2023,
        "description": "Inglehart-Welzel cultural map scores from the EVS/WVS 2023 release (latest available wave per country, 1996–2022). Four dimensions capturing cultural variation across societies.",

    },

    # ----- World Bank: Gini index -----
    {
        "name": "gini_index",
        "path": "world_bank/gini/API_*.csv",
        "parser": "csv",
        "format": "wide_years",
        "csv_skiprows": 4,
        "columns": {"country": "Country Name", "code": "Country Code"},
        "year": 2024,
        "index_name": "Gini index",
        "index_code_prefix": "wb",
        "code": "gini_index",
        "description": "Income inequality measure: 0 = perfect equality, 100 = perfect inequality. Based on household survey data from World Bank Poverty and Inequality Platform.",
    },

]





SOURCE_GROUPS: dict[str, tuple[str, str]] = {
    
    "cultural_index": (
        "Hofstede Insights",
        "Cultural dimensions (Power Distance, Individualism, etc.).",
    ),
    "corruption_data": (
        "Corruption Data Hub",
        "Press freedom and transparency indices (data.integritywatch).",
    ),
    "jeff_jones": (
        "Jeff M. Jones",
        "Country indices on conservatism and population diversity.",
    ),
    "numbeo": (
        "Numbeo",
        "User-contributed quality of life and cost-of-living indices.",
    ),
    "WJP_rule_of_law_index": (
        "World Justice Project",
        "Rule of law index and factor scores.",
    ),
    "wvs_evs": (
        "World Values Survey / European Values Study",
        "Inglehart-Welzel cultural map scores (traditional/secular, survival/self-expression, Welzel secular and emancipative values) and cultural clusters (EVS/WVS 2023 release).",
    ),
    "GLOBE": (
        "GLOBE",
        "Culturally endorsed leadership theory and societal culture dimensions (Phase 2, 2004).",
    ),
    "world_bank": (
        "World Bank",
        "Human Capital Index Plus and development indicators.",
    ),
    "our_world_in_data": (
        "Our World in Data",
        "Global development and democracy indices (EIU, V-Dem via OWID).",
    ),
    
}
"""Maps first path directory of each COUNTRY_INDICES entry to (display label, description).
Insertion order controls the display order in the HTML report."""


def get_source_key(entry: dict[str, Any]) -> str:
    """Derive source-group key from the first directory component of an entry's path."""
    return entry.get("path", "").split("/")[0]


def get_country_indices() -> list[dict[str, Any]]:
    """Return source definitions (for use by loaders)."""
    return list(COUNTRY_INDICES)





# Membership tables: one row per country, one column = cluster label.
# Used by cluster_countries_from_membership_table(config=...).

MEMBERSHIP_VECTORS: list[dict[str, Any]] = [
    {
        "name": "globe_societal_culture",
        "path": "GLOBE/GLOBE-Phase-2-Aggregated-Societal-Culture-Data.xls",
        "parser": "xlsx",
        "columns": {"country": "Country Name"},
        "cluster_col": "Country Cluster",
        "description": "Cluster of countries based on the GLOBE Phase 2 societal culture study.",
    },
    {
        "name": "income_group",
        "path": "world_bank/research_development_expenditure/Metadata_Country_API_GB.XPD.RSDV.GD.ZS_DS2_en_csv_v2_38.csv",
        "parser": "csv",
        "columns": {"country_code": "Country Code"},
        "cluster_col": "IncomeGroup",
        "description": "Cluster of countries based on the Income Group from the World Bank (from the metadata of the research and development expenditure).",
    },
    {
        "name": "inglehart_welzel_cluster",
        "path": "wvs_evs/F00016619-CulturalMapFinalEVSWVS_2023_latest_clean_augmented.csv",
        "parser": "csv",
        "columns": {"country": "country_name", "code": "iso3"},
        "cluster_col": "cluster",
        "description": "Cultural zone cluster from the Inglehart-Welzel World Cultural Map (IFFS 2023, WVS Wave 7 / EVS Wave 5).",

    },
]


def get_membership_vectors() -> list[dict[str, Any]]:
    """
    Return membership table configs for cluster_countries_from_membership_table.
    """
    return list(MEMBERSHIP_VECTORS)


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



def get_sources() -> list[str]:
    """
    Return list of source names.
    """
    sources = []
    for cfg in COUNTRY_INDICES:
        sources.append(cfg["index_code_prefix"])
    return set(sources)