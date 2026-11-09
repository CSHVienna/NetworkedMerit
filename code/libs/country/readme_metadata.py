"""
Parse data/external/country_indices/README.md for metric metadata (source, author, period, download date).
Use code/libs/country/config.py for index_name and description (regular indices, special cases, similarity matrices).
Used to show metric info in the choropleth report when the user clicks a subplot title.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from libs.country.config import COUNTRY_INDICES, SIMILARITY_MATRICES

# Default path to README (relative to project root)
DEFAULT_README_PATH = Path(__file__).resolve().parents[3] / "data" / "external" / "country_indices" / "README.md"

# Map index_code (cluster column without "cluster_") to exact README ## section title
INDEX_CODE_TO_README_SECTION: dict[str, str] = {
    # 5 Jeff Jones
    "jj_conservative_index": "Conservative Index",
    "jj_linguistic_diversity": "Country Population Diversity",
    "jj_racial_diversity": "Country Population Diversity",
    "jj_religious_diversity": "Country Population Diversity",
    "jj_total_diversity": "Country Population Diversity",
    # 2 Similarity matrices
    "country_food_similarity_matrix": 'Country Food Similarity Index "Distance" Matrix',
    "country_similarity_matrix": 'Country Similarity Index "Distance" Matrix',
    # 15 OWD / EIU
    "eiu_democracy_index": "Democracy Index",
    "owid_rule_of_law": "Rule of law index (OWD)",
    "owid_human_development_index": "Human Development Index",
    "owid_trust_in_others": "Trust in Others",
    "owid_academic_freedom_index": "Academic Freedom Index",
    "owid_democratic_culture_index": "Democratic Culture Index",
    "owid_egalitarian_democracy_index": "Egalitarian Democracy Index",
    "owid_equal_access_to_power_index": "Equal Access to Power Index",
    "owid_female_male_lfp_ratio": "Ratio of Female to Male Labor Force Participation",
    "owid_political_centralization_index": "Centralization of Political Power Index",
    "owid_labor_productivity_per_hour": "Labor Productivity per Hour",
    "owid_annual_working_hours": "Annual Working Hours per Worker",
    "owid_gender_development_index": "Gender Development Index",
    "owid_inequality_adjusted_hdi": "Inequality-adjusted Human Development Index",
    "owid_citizen_support_for_democracy": "Citizen Support for Democracy",
    # 4 Datahub
    "datahub_press_freedom": "Press Freedom Index",
    "datahub_tindex_facto": "Transparency Index",
    "datahub_tindex_jure": "Transparency Index",
    "datahub_tindex_total": "Transparency Index",
    # 9 WJP Rule of Law (all factors share same README section)
    "wjp_rol_overall_rule_of_law": "Rule of law index (WJP)",
    "wjp_rol_constraints_on_government_powers": "Rule of law index (WJP)",
    "wjp_rol_absence_of_corruption": "Rule of law index (WJP)",
    "wjp_rol_open_government": "Rule of law index (WJP)",
    "wjp_rol_fundamental_rights": "Rule of law index (WJP)",
    "wjp_rol_order_and_security": "Rule of law index (WJP)",
    "wjp_rol_regulatory_enforcement": "Rule of law index (WJP)",
    "wjp_rol_civil_justice": "Rule of law index (WJP)",
    "wjp_rol_criminal_justice": "Rule of law index (WJP)",
    # 6 Hofstede (all dimensions share same README section)
    "hofstede_pdi": "Hofstede dimension data matrix",
    "hofstede_idv": "Hofstede dimension data matrix",
    "hofstede_mas": "Hofstede dimension data matrix",
    "hofstede_uai": "Hofstede dimension data matrix",
    "hofstede_ltowvs": "Hofstede dimension data matrix",
    "hofstede_ivr": "Hofstede dimension data matrix",
    # 9 Numbeo (README has "Quality of Life" section for Numbeo)
    "numbeo_quality_of_life_index": "Quality of Life",
    "numbeo_purchasing_power_index": "Quality of Life",
    "numbeo_safety_index": "Quality of Life",
    "numbeo_health_care_index": "Quality of Life",
    "numbeo_cost_of_living_index": "Quality of Life",
    "numbeo_property_price_to_income_ratio": "Quality of Life",
    "numbeo_traffic_commute_time_index": "Quality of Life",
    "numbeo_pollution_index": "Quality of Life",
    "numbeo_climate_index": "Quality of Life",
    # 27 GLOBE Phase 2 (2004) — Leadership 
    "globe_performance_oriented": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_autocratic": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_modesty": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_charismatic_3_self_sacrifice": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_team_1_collaborative_team_orientation": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_decisive": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_diplomatic": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_face_saver": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_charismatic_1_visionary": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_humane_oriented": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_integrity": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_bureaucratic_procedural": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_administratively_competent": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_self_centred": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_autonomous": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_status_conscious": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_charismatic_2_inspirational": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_malevolent": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_team_2_team_integrator": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_internally_competitive_conflict_inducer": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_participative": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_charismatic_value_based_global": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_team_oriented_global": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_self_protective_global": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_participative_global": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_humane_oriented_global": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_autonomous_global": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    # 18 GLOBE Phase 2 (2004) — Societal Culture
    "globe_uncertainty_avoidance_societal_practices": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_future_orientation_societal_practices": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_power_distance_societal_practices": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_collectivism_i_societal_practices": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_humane_orientation_societal_practices": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_performance_orientation_societal_practices": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_collectivism_ii_societal_practices": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_gender_egalitarianism_societal_practices": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_assertiveness_societal_practices": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_uncertainty_avoidance_societal_values": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_future_orientation_societal_values": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_power_distance_societal_values": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_collectivism_i_societal_values": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_human_orientation_societal_values": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_performance_orientation_societal_values": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_collectivism_ii_societal_values": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_gender_egalitarianism_societal_values": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    "globe_assertiveness_societal_values": "GLOBE Phase 2 (2004) — Leadership and Societal Culture",
    # 2 World Bank
    "wb_gini_index": "Gini index",
    "wb_rd_expenditure_pct_gdp": "Research and development expenditure (% of GDP)",
    # 4 WVS/EVS Inglehart-Welzel
    "wvs_survival_vs_selfexpression": "Inglehart-Welzel World Cultural Map (WVS Wave 7)",
    "wvs_traditional_vs_secular": "Inglehart-Welzel World Cultural Map (WVS Wave 7)",
    "wvs_welzel_secular_values": "Inglehart-Welzel World Cultural Map (WVS Wave 7)",
    "wvs_welzel_emancipative_values": "Inglehart-Welzel World Cultural Map (WVS Wave 7)",
}

# Prefix-based fallback: index_codes starting with these prefixes map to the given README section.
# Checked when an exact match is not found in INDEX_CODE_TO_README_SECTION.
_INDEX_CODE_PREFIX_TO_README_SECTION: dict[str, str] = {
    "wb_hci_": "Human Capital Index Plus",
}


def _build_config_display_map() -> dict[str, dict[str, str]]:
    """
    Build index_code -> {index_name, description} from config (COUNTRY_INDICES and SIMILARITY_MATRICES).
    Covers regular indices, wide/xlsx value_columns, and similarity distance matrices.
    """
    out: dict[str, dict[str, str]] = {}
    for entry in COUNTRY_INDICES:
        prefix = entry.get("index_code_prefix", "")
        desc_top = entry.get("description", "")
        if "value_columns" in entry:
            for v in entry["value_columns"]:
                code = prefix + "_" + v["code"]
                out[code] = {
                    "index_name": v.get("index_name", v.get("code", code)),
                    "description": v.get("description", desc_top),
                }
        elif "xlsx_metrics" in entry:
            for m in entry["xlsx_metrics"]:
                code = prefix + "_" + m["code"]
                out[code] = {
                    "index_name": m.get("index_name", m.get("code", code)),
                    "description": m.get("description", desc_top),
                }
        else:
            code = prefix + "_" + entry["code"]
            out[code] = {
                "index_name": entry.get("index_name", entry.get("code", code)),
                "description": desc_top,
            }
    for entry in SIMILARITY_MATRICES:
        code = entry["code"]
        out[code] = {
            "index_name": entry.get("name", code),
            "description": entry.get("description", ""),
        }
    return out


_CONFIG_DISPLAY_MAP: dict[str, dict[str, str]] | None = None


def get_config_display_info(index_code: str) -> dict[str, str]:
    """Return index_name and description from config for index_code, or empty strings."""
    global _CONFIG_DISPLAY_MAP
    if _CONFIG_DISPLAY_MAP is None:
        _CONFIG_DISPLAY_MAP = _build_config_display_map()
    return _CONFIG_DISPLAY_MAP.get(index_code, {"index_name": "", "description": ""}).copy()


def display_label(code: str, code_to_name: dict[str, str] | None = None) -> str:
    """Return 'index_name (code)' for summary tables and report. Uses config and optional code_to_name fallback."""
    info = get_config_display_info(code)
    name = (info.get("index_name") or "").strip() or (code_to_name or {}).get(code) or code
    return f"{name} ({code})"


def _extract_url(cell: str) -> str:
    """Extract URL from markdown cell, e.g. <https://...> or plain URL."""
    cell = cell.strip()
    m = re.search(r"<([^>]+)>", cell)
    if m:
        return m.group(1).strip()
    if cell.startswith("http"):
        return cell
    return cell


def parse_readme(readme_path: Path | None = None) -> dict[str, dict[str, Any]]:
    """
    Parse README.md and return a dict: section_title -> {author, source, period?, download_date}.
    Section titles are the exact ## lines (e.g. "Conservative Index", "Rule of law index (WJP)").
    """
    path = readme_path or DEFAULT_README_PATH
    text = path.read_text(encoding="utf-8")
    sections: dict[str, dict[str, Any]] = {}
    current_section: str | None = None
    in_table = False
    table_key: str | None = None

    for line in text.splitlines():
        stripped = line.strip()
        # New ## section
        if stripped.startswith("## ") and not stripped.startswith("###"):
            in_table = False
            current_section = stripped[3:].strip()  # drop "## "
            sections[current_section] = {
                "author": "",
                "source": "",
                "period": "",
                "download_date": "",
            }
            continue
        if current_section is None:
            continue
        # Table row: | **Key** | value |
        if "|" in line and "**" in line:
            parts = [p.strip() for p in line.split("|") if p.strip()]
            if len(parts) >= 2 and parts[0].startswith("**") and parts[0].endswith("**"):
                key = parts[0].strip("*").strip().lower()
                value = parts[1].strip()
                if key == "source":
                    sections[current_section]["source"] = _extract_url(value)
                elif key == "author":
                    sections[current_section]["author"] = value
                elif key == "period":
                    sections[current_section]["period"] = value
                elif key == "download date":
                    sections[current_section]["download_date"] = value
        # End of section (horizontal rule)
        if stripped == "---":
            in_table = False
    return sections


def get_metric_metadata(
    index_code: str,
    metric_display_name: str,
    readme_path: Path | None = None,
) -> dict[str, Any]:
    """
    Return metadata for a metric for use in the choropleth report popup.
    index_code: e.g. "eiu_democracy_index" (cluster column without "cluster_").
    metric_display_name: fallback name when config has no index_name.
    Returns dict with keys: metric_name (from config index_name when available), description, author, source, period, download_date.
    """
    config_info = get_config_display_info(index_code)
    index_name = (config_info.get("index_name") or "").strip() or metric_display_name
    description = (config_info.get("description") or "").strip()

    sections = parse_readme(readme_path)
    section_title = INDEX_CODE_TO_README_SECTION.get(index_code)
    if not section_title:
        for prefix, section in _INDEX_CODE_PREFIX_TO_README_SECTION.items():
            if index_code.startswith(prefix):
                section_title = section
                break
    if not section_title or section_title not in sections:
        return {
            "metric_name": index_name,
            "description": description,
            "author": "",
            "source": "",
            "period": "",
            "download_date": "",
        }
    row = sections[section_title]
    return {
        "metric_name": index_name,
        "description": description,
        "author": row.get("author", ""),
        "source": row.get("source", ""),
        "period": row.get("period", ""),
        "download_date": row.get("download_date", ""),
    }
