"""Constants shared across libraries, scripts and notebooks.

One place for what several figures and tables must agree on: the hiring
signals and their groups (with IDs and colors), the cultural dimensions, the
survey color scheme and the category maps between survey answers and the
inferred demographics of the targeted authors.
"""

from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Hiring signals (Figures 2 and 3, SI tables)
# ---------------------------------------------------------------------------
# Signal groups, in the order of the Figure 3 legend. The position of a signal
# in its group gives its ID (R1, R2, ..., G1, ..., A3).
SIGNAL_GROUPS: dict[str, list[str]] = {
    "Relational signals": ["Broker advantages", "Chaperone effects", "Guilt by association"],
    "In-group signals": ["Gender homophily", "Location homophily"],
    "Achievement signals": ["Cumulative advantage", "Institutional prestige", "Seniority"],
}
GROUP_ID_PREFIX: dict[str, str] = {
    "Relational signals": "R",
    "In-group signals": "G",
    "Achievement signals": "A",
}
SIGNAL_IDS: dict[str, str] = {
    signal: f"{GROUP_ID_PREFIX[group]}{i}"
    for group, signals in SIGNAL_GROUPS.items()
    for i, signal in enumerate(signals, start=1)
}
# Figure 2 lists the achievement signals in another order.
FIG2_SIGNAL_ORDER: dict[str, list[str]] = {
    **SIGNAL_GROUPS,
    "Achievement signals": ["Institutional prestige", "Seniority", "Cumulative advantage"],
}

# Group colors: Figure 3 and the SI tables. Figure 2 uses near-identical
# shades; set FIG2_GROUP_COLORS = GROUP_COLORS to make them the same.
GROUP_COLORS: dict[str, str] = {
    "Relational signals": "#1267B3",   # blue
    "In-group signals": "#E51A2D",     # red
    "Achievement signals": "#16A03A",  # green
}
FIG2_GROUP_COLORS: dict[str, str] = {
    "Relational signals": "#1f6db5",
    "In-group signals": "#e41e32",
    "Achievement signals": "#169b3a",
}

# Display names of signals (data key -> label); unlisted signals keep their key.
SIGNAL_LABELS: dict[str, str] = {
    "Broker advantages": "Broker advantage",
    "Chaperone effects": "Chaperone effect",
    "Guilt by association": "Guilt-by-association",
    "Cumulative advantage": "Rich-get-richer",
}
# Same, naming the "signal present" level (legend of the positive-only Figure 3).
SIGNAL_LABELS_WITH_LEVEL: dict[str, str] = {
    "Broker advantages": "Broker advantage (referred)",
    "Chaperone effects": "Chaperone effect (prestigious co-author)",
    "Guilt by association": "Guilt-by-association (unethical co-author)",
    "Gender homophily": "Gender homophily (same gender)",
    "Location homophily": "Location homophily (same country)",
    "Cumulative advantage": "Rich-get-richer (many more citations)",
    "Institutional prestige": "Institutional prestige (top-ranked)",
    "Seniority": "Seniority (much more experience)",
}
# Predictor names of the p-value tables -> signal (data key of the value tables).
PREDICTOR_SIGNALS: dict[str, str] = {
    "Trusted referral": "Broker advantages",
    "Prestigious collaboration": "Chaperone effects",
    "Unethical collaboration": "Guilt by association",
    "Gender homophily": "Gender homophily",
    "Location homophily": "Location homophily",
    "Citation count": "Cumulative advantage",
    "Institutional prestige": "Institutional prestige",
    "Work experience": "Seniority",
}

# Contrasts (levels compared with the reference level) of each signal, from
# most to least of the signal.
SIGNAL_CONTRASTS: dict[str, list[str]] = {
    "Broker advantages": ["Referred by someone trusted", "Not referred by someone trusted"],
    "Chaperone effects": ["Worked with prestigious scholar", "Not worked with prestigious scholar"],
    "Guilt by association": ["Worked with unethical scholar", "Not worked with unethical scholar"],
    "Gender homophily": ["Same gender", "Different gender"],
    "Location homophily": ["Lives in same country", "Does not live in same country"],
    "Cumulative advantage": ["Much more citations", "More citations", "Less citations",
                             "Much less citations"],
    "Institutional prestige": ["Graduated highly ranked", "Not graduated highly ranked"],
    "Seniority": ["Much more experience", "More experience", "Less experience",
                  "Much less experience"],
}
# Display names of contrasts whose data label reads badly (citations are
# countable: "fewer", not "less"). Data keys stay as they are, since the line
# signs are derived from their wording (`libs.effects.contrasts`).
CONTRAST_DISPLAY_LABELS: dict[str, str] = {
    "Much more citations": "Many more citations",
    "Less citations": "Fewer citations",
    "Much less citations": "Far fewer citations",
}
# All contrasts in Figure 3 legend order (by signal ID).
CONTRAST_ORDER: list[str] = [c for s in SIGNAL_IDS for c in SIGNAL_CONTRASTS[s]]


# ---------------------------------------------------------------------------
# Cultural dimensions
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CulturalDimension:
    """One cultural dimension and where it lives in each input file."""
    key: str          # results/pre/cultural_indices/country_<key>.csv
    label: str        # display name ("Power distance")
    panel: str        # `panel` value in the Figure 3 tables
    index_col: str    # column in results/pre/predicted_probabilities/fig3_country_indices.csv
    value_col: str    # model z-score column in country_<key>.csv
    table_key: str    # si_table_<table_key>_predicted_probabilities.csv in (traditionalism: wvs), predicted_probabilities*_<table_key>.tex out


CULTURAL_DIMENSIONS: dict[str, CulturalDimension] = {d.key: d for d in (
    CulturalDimension("universalism", "Universalism", "a_universalism",
                      "universalism_index", "universalism_index_z_model", "universalism"),
    CulturalDimension("collectivism", "Collectivism", "b_collectivism",
                      "collectivism_index", "collectivism_z_model", "collectivism"),
    CulturalDimension("power_distance", "Power distance", "c_power_distance",
                      "powerdistance_index", "power_distance_z_model", "powerdistance"),
    CulturalDimension("traditionalism", "Traditionalism", "d_traditionalism",
                      "traditionalism_index",
                      "traditionalism_index_z_model (higher = more traditional)",
                      "traditionalism"),
)}

# Diverging scale of the cultural dimensions (maps and the Figure 3 strip):
# low pole (brown) -> neutral at z = 0 -> high pole (purple).
CULTURE_PALETTE: tuple[str, ...] = ("#9D7116", "#E6CF8F", "#E8E7E2", "#C5B7D8", "#523381")
CULTURE_LOW_COLOR, CULTURE_HIGH_COLOR = "#7A5712", "#523381"   # pole labels
MISSING_COLOR = "#DCDCDC"                                      # countries without data

# Categorical palette for anything without a fixed color (tableau-like).
CATEGORICAL_PALETTE: tuple[str, ...] = (
    "#1267B3", "#FF7F0E", "#16A03A", "#E51A2D",
    "#8C3F22", "#8E63C7", "#FF66B3", "#D8A700",
    "#17BECF", "#7F7F7F", "#BCBD22", "#9467BD",
)

# ---------------------------------------------------------------------------
# Survey figures
# ---------------------------------------------------------------------------
MAIN_COLOR = "#4878a8"        # respondents / self-reported
COMPARE_COLOR = "#d1854f"     # targeted authors / inferred
RESIDUAL_COLOR = "#e8e8e6"
RESIDUAL_ALPHA = 0.45
GRID_COLOR = "#dddddd"
TEXT_COLOR = "#444444"

# ---------------------------------------------------------------------------
# Survey answers and inferred demographics
# ---------------------------------------------------------------------------
UNANSWERED = "No answer"      # respondents with no recorded answer
SKIPPED_CODE = "-99"          # Qualtrics: item seen but not answered
OTHERS = "Others"             # bucket for categories cut from a long tail

# Non-substantive answers: plotted last and faded, left out of metrics.
RESIDUALS = frozenset({
    "Do not know", "No answer", "Prefer not to disclose", "Prefer not to answer",
    "Other", OTHERS, "Multiple", "Unknown",
})

# Inferred values of the targeted authors -> survey labels (unmapped: dropped).
GENDER_MAP = {"male": "Male", "mostly_male": "Male",
              "female": "Female", "mostly_female": "Female",
              "andy": "Unknown", "unknown": "Unknown"}
RACE_MAP = {"white": "White/Caucasian", "api": "Asian", "black": "Black",
            "hispanic": "Hispanic/Latino"}
