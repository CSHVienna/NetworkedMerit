"""Contrast labels of the hiring signals: sign, line ID and ordering.

A *contrast* is one level of a signal compared with its reference level, e.g.
"Referred by someone trusted" (R1+) or "Much less citations" (A1--). Two-level
signals get ``+`` / ``-``; four-level ones ``++ / + / - / --``.
"""

from libs.utils.constants import (CONTRAST_ORDER, PREDICTOR_SIGNALS, SIGNAL_CONTRASTS, SIGNAL_GROUPS,
                                  SIGNAL_IDS)

# Substrings that mark a "positive" contrast (the signal is present / stronger).
POSITIVE_KEYWORDS = ("much more", "worked with", "same gender",
                     "graduated", "lives in", "referred by")
# Prefixes that force a contrast to be negative, even if it contains a positive
# keyword (e.g. "Does not live in same country").
NEGATIVE_PREFIXES = ("not ", "does not", "different")
# Prefix -> sign of the four-level signals, checked before the keyword rule.
LEVEL_SUFFIXES = (("much more", "++"), ("much less", "--"), ("more", "+"), ("less", "-"))


def is_positive_contrast(label: str) -> bool:
    """Whether a contrast label says the signal is present (or stronger)."""
    s = str(label).strip().lower()
    if s.startswith(NEGATIVE_PREFIXES):
        return False
    return any(kw in s for kw in POSITIVE_KEYWORDS)


def contrast_suffix(label: str) -> str:
    """Sign of a contrast: ``++ / + / - / --`` (e.g. "More citations" -> "+")."""
    s = str(label).strip().lower()
    for prefix, suffix in LEVEL_SUFFIXES:
        if s.startswith(prefix):
            return suffix
    return "+" if is_positive_contrast(label) else "-"


def line_id(signal: str, contrast: str) -> str:
    """ID of one line of Figure 3, e.g. ("Seniority", "More experience") -> "A3+".

    ``signal`` is a data key ("Seniority") or a predictor name of the p-value
    tables ("Work experience").
    """
    signal = PREDICTOR_SIGNALS.get(signal, signal)
    return SIGNAL_IDS[signal] + contrast_suffix(contrast)


def signal_of(contrast: str) -> str:
    """Signal (data key) a contrast belongs to, e.g. "More citations" -> "Cumulative advantage"."""
    for signal, contrasts in SIGNAL_CONTRASTS.items():
        if contrast in contrasts:
            return signal
    raise KeyError(f"contrast not in SIGNAL_CONTRASTS: {contrast!r}")


def line_order() -> list[str]:
    """Line IDs in Figure 3 legend order (R1+, R1-, ..., A3--)."""
    return list(line_contrasts())


def line_contrasts() -> dict[str, str]:
    """``{line ID: contrast}`` in Figure 3 legend order (R1+: "Referred by someone trusted", ...)."""
    return {line_id(signal, c): c for signal in SIGNAL_IDS for c in SIGNAL_CONTRASTS[signal]}


def line_tree() -> dict[str, dict[str, dict[str, str]]]:
    """``{group: {signal: {line ID: contrast}}}`` in Figure 3 legend order."""
    return {group: {s: {line_id(s, c): c for c in SIGNAL_CONTRASTS[s]} for s in signals}
            for group, signals in SIGNAL_GROUPS.items()}


def sort_contrasts(table, column: str = "contrast"):
    """Rows of ``table`` in Figure 3 legend order of ``column`` (adds ``row_order``)."""
    missing = set(table[column]) - set(CONTRAST_ORDER)
    if missing:
        raise KeyError(f"contrasts not in CONTRAST_ORDER: {missing}")
    table = table.copy()
    table["row_order"] = table[column].map(CONTRAST_ORDER.index)
    return table.sort_values("row_order").reset_index(drop=True)
