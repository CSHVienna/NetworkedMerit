"""Survey questions used in the analysis: export columns and how to plot them."""

from dataclasses import dataclass

from libs.utils.constants import UNANSWERED

# Question export tag -> Qualtrics column of its answer code (single-item
# questions). Also kept by batch_qualtrics_codes.py in
# data/survey/labels/qualtrics_question_ids.json.
QUALTRICS_COLUMNS = {
    "AC9": "QID1214053769",   # main research area
    "SD1": "QID1214053700",   # gender
    "SD2": "QID1214053701",   # birth year
    "SD3": "QID1214053702",   # country of birth
    "SD4": "QID1214053703",   # country of residence
    "SD7": "QID1214053706",   # ethnicity
}

# Label of the "-99" code (seen but not answered) per question family.
SKIPPED_LABELS = {"SA": "Do not know", "SD": UNANSWERED}


def skipped_label_default(question: str) -> str:
    """"-99" label of a question when its labels file does not set one."""
    return SKIPPED_LABELS.get(question[:2], UNANSWERED)


@dataclass(frozen=True)
class Question:
    """How to plot one survey question (plot_survey_descriptives.py).

    kind:   "hbar" (100% stacked bars per item), "vbar" (bars per answer) or
            "vs_targeted" (respondents vs targeted authors)
    name:   short name used in file names
    title:  plot title (shown with --title)
    order:  answer order: "labels" (data/survey/labels/<id>.json), "likert"
            (impact scale, diverging colors), "numeric", "frequency" or None
    top_coverage: keep the largest answers covering this share, rest -> "Others"
    target: attribute of the targeted authors compared against (vs_targeted)
    countries: answers are countries -> shown with their short names
    """
    kind: str
    name: str
    title: str | None
    order: str | None = "labels"
    top_coverage: float | None = None
    target: str | None = None
    countries: bool = False


QUESTIONS: dict[str, Question] = {
    "SA1": Question("hbar", "success_factors_hiring",
                    "Perceived impact on success in academic hiring", order="likert"),
    "SA3": Question("vbar", "network_impact_career",
                    "Have your personal and academic networks had an impact on "
                    "your academic career?", order="likert"),
    "SD1": Question("vs_targeted", "gender",
                    "To which of the following genders do you identify the most?",
                    order="frequency", target="inferred_gender"),
    "SD2": Question("vbar", "birth_year", "In what year were you born?", order="numeric"),
    "SD3": Question("vbar", "country_born", "In which country were you born?",
                    order="frequency", top_coverage=0.6, countries=True),
    "SD4": Question("vs_targeted", "country_residence",
                    "In which country do you currently live?",
                    order="frequency", top_coverage=0.6, target="country", countries=True),
    "SD7": Question("vs_targeted", "ethnicity",
                    "Which of the following categories do you identify with?",
                    order="frequency", target="inferred_race"),
    "SD8": Question("vbar", "financial_situation",
                    "How do you feel about your financial situation?"),
    "SD9": Question("vbar", "parents_higher_education",
                    "Did either of your parents complete higher education? (e.g., university)"),
}
FILE_SUFFIX = {"hbar": "hbar", "vbar": "vbar", "vs_targeted": "respondents_vs_targeted"}

# Pseudo-question: country of birth vs country of residence (per-country table).
MOBILITY = "SD3_SD4"


def file_stem(question: str) -> str:
    """``<id>_<name>_<kind>`` (e.g. SA1_success_factors_hiring_hbar)."""
    spec = QUESTIONS[question]
    return f"{question}_{spec.name}_{FILE_SUFFIX[spec.kind]}"
