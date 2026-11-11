"""libs.utils.constants (consistency) and libs.effects.contrasts"""

import pandas as pd
import pytest

from libs.effects import contrasts
from libs.utils import constants as c

# Signs as listed by hand in the original multiple-testing notebook.
EXPECTED_SIGNS = {
    "Referred by someone trusted": "+", "Not referred by someone trusted": "-",
    "Worked with prestigious scholar": "+", "Not worked with prestigious scholar": "-",
    "Worked with unethical scholar": "+", "Not worked with unethical scholar": "-",
    "Same gender": "+", "Different gender": "-",
    "Lives in same country": "+", "Does not live in same country": "-",
    "Graduated highly ranked": "+", "Not graduated highly ranked": "-",
    "Much more citations": "++", "More citations": "+", "Less citations": "-",
    "Much less citations": "--",
    "Much more experience": "++", "More experience": "+", "Less experience": "-",
    "Much less experience": "--",
}


def test_signal_registries_agree():
    signals = [s for group in c.SIGNAL_GROUPS.values() for s in group]
    assert sorted(signals) == sorted(s for g in c.FIG2_SIGNAL_ORDER.values() for s in g)
    assert set(c.SIGNAL_CONTRASTS) == set(signals) == set(c.SIGNAL_IDS)
    assert set(c.PREDICTOR_SIGNALS.values()) == set(signals)
    assert set(c.GROUP_COLORS) == set(c.FIG2_GROUP_COLORS) == set(c.SIGNAL_GROUPS)
    assert set(c.SIGNAL_LABELS_WITH_LEVEL) == set(signals)


def test_signal_ids():
    assert c.SIGNAL_IDS["Broker advantages"] == "R1"
    assert c.SIGNAL_IDS["Location homophily"] == "G2"
    assert c.SIGNAL_IDS["Seniority"] == "A3"
    assert len(c.CONTRAST_ORDER) == 20 == len(set(c.CONTRAST_ORDER))


def test_cultural_dimensions():
    dims = list(c.CULTURAL_DIMENSIONS.values())
    assert [d.panel[0] for d in dims] == ["a", "b", "c", "d"]
    assert c.CULTURAL_DIMENSIONS["power_distance"].table_key == "powerdistance"


@pytest.mark.parametrize("contrast, sign", EXPECTED_SIGNS.items())
def test_contrast_suffix(contrast, sign):
    assert contrasts.contrast_suffix(contrast) == sign
    assert contrasts.is_positive_contrast(contrast) == (sign in ("+", "++") and
                                                        not contrast.startswith("More"))


def test_line_ids_and_order():
    assert contrasts.line_id("Work experience", "Much less experience") == "A3--"
    assert contrasts.line_id("Broker advantages", "Referred by someone trusted") == "R1+"
    order = contrasts.line_order()
    assert order[:2] == ["R1+", "R1-"] and order[-4:] == ["A3++", "A3+", "A3-", "A3--"]
    assert len(order) == len(set(order)) == 20


def test_sort_contrasts():
    table = pd.DataFrame({"contrast": ["Less citations", "Same gender", "Much more citations"]})
    out = contrasts.sort_contrasts(table)
    assert list(out["contrast"]) == ["Same gender", "Much more citations", "Less citations"]
    with pytest.raises(KeyError):
        contrasts.sort_contrasts(pd.DataFrame({"contrast": ["unknown"]}))
