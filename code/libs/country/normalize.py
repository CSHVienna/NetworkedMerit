"""
Country name normalization: resolve variants/short names to canonical name and ISO3.

Uses pycountry to resolve country name → ISO 3166-1 alpha-3 code. Given a country name,
returns canonical name, code, and stable id.

- country_name: canonical name in title case (from ISO/pycountry)
- country_code: ISO 3166-1 alpha-3 (None when not a country, e.g. World, Bavaria)
- country_id: canonical name lowercased, spaces replaced by underscore
"""

from __future__ import annotations

from typing import NamedTuple

# Common shortenings and variants → canonical name (used before pycountry lookup)
# Includes variants from similarity/distance matrices (e.g. "Rep. of Congo", "Dem. Rep. of Congo").
COUNTRY_ALIASES: dict[str, str] = {
    "canada (english-speaking)": "Canada",
    "canada (french-speaking)": "Canada",
    "dominican rep": "Dominican Republic",
    "dominican rep.": "Dominican Republic",
    "dominican republic": "Dominican Republic",
    "dem. rep. congo": "Democratic Republic of the Congo",
    "dem. rep. of congo": "Democratic Republic of the Congo",
    "de. rep. congo": "Democratic Republic of the Congo",
    "democratic republic of congo": "Democratic Republic of the Congo",
    "democratic republic of the congo": "Democratic Republic of the Congo",
    "drc": "Democratic Republic of the Congo",
    "rep. congo": "Republic of the Congo",
    "rep. of congo": "Republic of the Congo",
    "republic of congo": "Republic of the Congo",
    "republic of the congo": "Republic of the Congo",
    "united states": "United States",
    "united states of america": "United States",
    "usa": "United States",
    "u.s.a.": "United States",
    "united kingdom": "United Kingdom",
    "uk": "United Kingdom",
    "great britain": "United Kingdom",
    "russia": "Russian Federation",
    "russian federation": "Russian Federation",
    "iran": "Iran (Islamic Republic of)",
    "iran (islamic republic of)": "Iran (Islamic Republic of)",
    "korea south": "Korea, Republic of",
    "south korea": "Korea, Republic of",
    "republic of korea": "Korea, Republic of",
    "north korea": "Korea, Democratic People's Republic of",
    "viet nam": "Viet Nam",
    "vietnam": "Viet Nam",
    "tanzania": "Tanzania, United Republic of",
    "united republic of tanzania": "Tanzania, United Republic of",
    "venezuela": "Venezuela (Bolivarian Republic of)",
    "venezuela (bolivarian republic of)": "Venezuela (Bolivarian Republic of)",
    "bolivia": "Bolivia (Plurinational State of)",
    "bolivia (plurinational state of)": "Bolivia (Plurinational State of)",
    "syria": "Syrian Arab Republic",
    "syrian arab republic": "Syrian Arab Republic",
    "laos": "Lao People's Democratic Republic",
    "lao pdr": "Lao People's Democratic Republic",
    "brunei": "Brunei Darussalam",
    "brunei darussalam": "Brunei Darussalam",
    "trinidad & tobago": "Trinidad and Tobago",
    "trinidad and tobago": "Trinidad and Tobago",
    "guinea bissau": "Guinea-Bissau",
    "guinea-bissau": "Guinea-Bissau",
    "ivory coast": "Côte d'Ivoire",
    "côte d'ivoire": "Côte d'Ivoire",
    "cote d'ivoire": "Côte d'Ivoire",
    "reunion": "Réunion",
    "réunion": "Réunion",
    "taiwan": "Taiwan, Province of China",
    "taiwan, province of china": "Taiwan, Province of China",
    "palestine": "Palestine, State of",
    "palestine, state of": "Palestine, State of",
    "macedonia": "North Macedonia",
    "north macedonia": "North Macedonia",
    "republic of macedonia": "North Macedonia",
    "czech republic": "Czechia",
    "czechia": "Czechia",
    "czech rep": "Czechia",
    "turkey": "Türkiye",
    "türkiye": "Türkiye",
    "new caledonia": "New Caledonia",
    "falkland islands": "Falkland Islands (Malvinas)",
    "falkland islands (malvinas)": "Falkland Islands (Malvinas)",
    "virgin islands (british)": "Virgin Islands (British)",
    "virgin islands (u.s.)": "Virgin Islands (U.S.)",
    "uae": "United Arab Emirates",
    "united arab emirates": "United Arab Emirates",
    "ussr": "Russian Federation",  # historical
    "kosovo": "Kosovo",
    "hong kong": "Hong Kong",
    "macau": "Macao",
    "macao": "Macao",
    "kyrgyz rep": "Kyrgyzstan",
    "kyrgyzstan": "Kyrgyzstan",
    "slovak rep": "Slovakia",
    "slovakia": "Slovakia",
    "macedonia rep": "North Macedonia",
    "cent afr rep": "Central African Republic",
    "central african republic": "Central African Republic",
    "equat. guinea": "Equatorial Guinea",
    "equatorial guinea": "Equatorial Guinea",
    "rep congo": "Republic of the Congo",
    "dem rep congo": "Democratic Republic of the Congo",
}


# GLOBE split countries: raw name → merged name (merge rows and average metrics).
# Used when loading GLOBE Phase 2 data so that e.g. "South Africa (Black Sample)" and "South Africa (White Sample)" become one "South Africa" row with averaged values.
GLOBE_COUNTRY_MERGE: dict[str, str] = {
    "South Africa (Black Sample)": "South Africa",
    "South Africa (White Sample)": "South Africa",
    "French Switzerland": "Switzerland",
    "Switzerland": "Switzerland",
    "Germany (WEST)": "Germany",
    "Germany (EAST)": "Germany",
}


class ResolvedCountry(NamedTuple):
    country_name: str
    country_code: str | None
    country_id: str


def is_valid_iso_country_code(code: str | None) -> bool:
    """Return True only if code is a valid ISO 3166-1 alpha-2 or alpha-3 country code.
    Rejects non-ISO codes (e.g. World Bank regions: EAS, EAP, MNA, MEA)."""
    if code is None or not str(code).strip():
        return False
    try:
        import pycountry
        c = str(code).strip().upper()
        if len(c) == 2:
            return pycountry.countries.get(alpha_2=c) is not None
        if len(c) == 3 and c.isalpha():
            return pycountry.countries.get(alpha_3=c) is not None
    except ImportError:
        pass
    return False


def _to_id(name: str) -> str:
    """Canonical name → country_id: lowercase, spaces and punctuation → underscore."""
    s = name.lower().strip()
    for c in " '-.,()":
        s = s.replace(c, "_")
    while "__" in s:
        s = s.replace("__", "_")
    return s.strip("_")


def resolve(
    country_original: str,
    country_code_original: str | None = None,
    *,
    _pycountry=None,
) -> ResolvedCountry:
    """
    Resolve raw country name (and optional code) to standardized fields.

    Parameters
    ----------
    country_original : raw name from source (e.g. "Dominican Rep", "Finland")
    country_code_original : optional ISO code from source (e.g. "DOM", "FIN")

    Returns
    -------
    ResolvedCountry with country_name (title), country_code (ISO3 or None), country_id (lower_underscore).
    """
    try:
        import pycountry
    except ImportError:
        pc = None
    else:
        pc = _pycountry or pycountry

    raw = (country_original or "").strip()
    if not raw:
        return ResolvedCountry("", None, "")

    raw_lower = raw.lower()
    canonical = COUNTRY_ALIASES.get(raw_lower)

    # Normalize source code to 2/3 letter uppercase for validation
    code_orig = (country_code_original or "").strip().upper() if country_code_original else ""
    valid_code = (
        len(code_orig) in (2, 3) and code_orig.isalpha()
    )

    # If source provided a code, use it only when pycountry recognizes it as ISO 3166-1.
    # Non-ISO codes (e.g. World Bank regions: EAS, EAP, MNA, MEA) must get country_code=None
    # so is_country=False and they are excluded from country-only views.
    if valid_code and pc:
        if len(code_orig) == 2:
            c = pc.countries.get(alpha_2=code_orig)
        else:
            c = pc.countries.get(alpha_3=code_orig)
        if c is not None:
            name = c.name or canonical or raw.title()
            cid = _to_id(name)
            return ResolvedCountry(name, c.alpha_3, cid)
        # Pycountry did not recognize the code (e.g. EAS, EAP) — treat as non-country
        name = canonical or raw.title()
        cid = _to_id(name)
        return ResolvedCountry(name, None, cid)
    if valid_code and not pc:
        # Pycountry missing: keep source code so we don't lose it (e.g. AFG for Afghanistan)
        name = canonical or raw.title()
        cid = _to_id(name)
        return ResolvedCountry(name, code_orig, cid)

    # Resolve by name: alias first, then pycountry fuzzy
    if canonical is None and pc:
        try:
            results = pc.countries.search_fuzzy(raw)
            if results:
                c = results[0]
                canonical = c.name
        except (LookupError, AttributeError):
            pass

    if canonical is None:
        canonical = raw.title()

    country_name = canonical
    country_code = None
    if pc:
        for candidate in (canonical, raw):
            try:
                results = pc.countries.search_fuzzy(candidate)
                if results:
                    c = results[0]
                    country_name = c.name or canonical
                    country_code = c.alpha_3
                    break
            except (LookupError, AttributeError):
                continue

    country_id = _to_id(country_name)
    return ResolvedCountry(country_name, country_code, country_id)
