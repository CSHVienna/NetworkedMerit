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
# Signal groups, in the order of the Figure 3 legend, which Figure 2 follows too.
# The position of a signal in its group gives its ID (R1, R2, ..., G1, ..., A3).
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

# Group colors: every figure and table.
GROUP_COLORS: dict[str, str] = {
    "Relational signals": "#1267B3",   # blue
    "In-group signals": "#E51A2D",     # red
    "Achievement signals": "#16A03A",  # green
}

# Display names of signals (data key -> label); unlisted signals keep their key.
SIGNAL_LABELS: dict[str, str] = {
    "Broker advantages": "Broker advantage",
    "Chaperone effects": "Chaperone effect",
    "Guilt by association": "Guilt-by-association",
    "Cumulative advantage": "Rich-get-richer",
    "Seniority": "Seniority effect",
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
    "Seniority": "Seniority effect (much more experience)",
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
# All contrasts in Figure 3 legend order (by signal ID); also the row order of Figure 2.
CONTRAST_ORDER: list[str] = [c for s in SIGNAL_IDS for c in SIGNAL_CONTRASTS[s]]

# Significance threshold of every test (Figure 3, BH correction, SI tables, summaries).
ALPHA = 0.05


# ---------------------------------------------------------------------------
# Cultural dimensions
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CulturalDimension:
    """One cultural dimension: its names and where it lives in each input file."""
    key: str          # results/pre/cultural_indices/country_<key>.csv
    label: str        # display name ("Power distance")
    poles: tuple[str, str]   # low and high pole ("low power distance", ...)
    zscored: bool     # z-scored across countries (universalism: mean of z-scores)
    panel: str        # `panel` value in the Figure 3 tables
    index_col: str    # column in results/pre/predicted_probabilities/fig3_country_indices.csv
    value_col: str    # model z-score column in country_<key>.csv
    table_key: str    # predicted_probabilities*_<table_key>.tex out
    values_key: str = ""     # si_table_<values_key>_predicted_probabilities.csv in (default: table_key)
    axis_label: str = ""     # "low → high" label (default: both poles)

    @property
    def values_stem(self) -> str:
        return self.values_key or self.table_key

    @property
    def pole_axis(self) -> str:
        """Both poles with an arrow, e.g. "particularistic → universalistic"."""
        return self.axis_label or f"{self.poles[0]} → {self.poles[1]}"


CULTURAL_DIMENSIONS: dict[str, CulturalDimension] = {d.key: d for d in (
    CulturalDimension("universalism", "Universalism", ("particularistic", "universalistic"), False,
                      "a_universalism", "universalism_index", "universalism_index_z_model",
                      "universalism"),
    CulturalDimension("collectivism", "Collectivism", ("individualistic", "collectivistic"), True,
                      "b_collectivism", "collectivism_index", "collectivism_z_model",
                      "collectivism"),
    CulturalDimension("power_distance", "Power distance",
                      ("low power distance", "high power distance"), True,
                      "c_power_distance", "powerdistance_index", "power_distance_z_model",
                      "powerdistance", axis_label="low → high power distance"),
    CulturalDimension("traditionalism", "Traditionalism", ("secular", "traditional"), True,
                      "d_traditionalism", "traditionalism_index",
                      "traditionalism_index_z_model (higher = more traditional)",
                      "traditionalism", values_key="wvs"),
)}
# `panel` value of the Figure 3 tables -> dimension label.
PANEL_LABELS: dict[str, str] = {d.panel: d.label for d in CULTURAL_DIMENSIONS.values()}

# Diverging scale of the cultural dimensions (maps and the Figure 3 strip):
# low pole (brown) -> neutral at z = 0 -> high pole (purple).
CULTURE_PALETTE: tuple[str, ...] = ("#9D7116", "#E6CF8F", "#E8E7E2", "#C5B7D8", "#523381")
CULTURE_LOW_COLOR, CULTURE_HIGH_COLOR = "#7A5712", "#523381"   # pole labels
MISSING_COLOR = "#DCDCDC"                                      # countries without data

# ---------------------------------------------------------------------------
# Survey figures
# ---------------------------------------------------------------------------
MAIN_COLOR = "#4878a8"        # respondents / self-reported
COMPARE_COLOR = "#d1854f"     # targeted authors / inferred
RESIDUAL_COLOR = "#e8e8e6"
RESIDUAL_ALPHA = 0.45

# ---------------------------------------------------------------------------
# Neutral greys, shared by every figure
# ---------------------------------------------------------------------------
INK_COLOR = "#222222"         # main text (= axes.labelcolor of paper.mplstyle)
TEXT_COLOR = "#444444"        # secondary text: annotations, values
MUTED_COLOR = "#a0a0a0"       # faded text (e.g. non-significant cells)
REFERENCE_COLOR = "#8c8c8c"   # reference lines (zero, ...) and hatching
GRID_COLOR = "#dddddd"        # grids, cell borders, rules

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
