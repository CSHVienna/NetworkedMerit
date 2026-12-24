"""Answer-code labels of survey questions, from the Qualtrics API.

Used by `code/scripts_py/batch_qualtrics_codes.py`, which writes them as the
<tag>.json / <tag>_items.json files that `libs.survey.descriptives` reads.
"""

from __future__ import annotations

import csv
import html
import io
import json
import re
import zipfile
from pathlib import Path

from libs.qualtrics.client import Qualtrics
from libs.utils.constants import SKIPPED_CODE


def clean(text: str) -> str:
    """Display text without HTML tags, entities or repeated whitespace."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return " ".join(text.split())


def _ordered(options: dict, order) -> list[str]:
    """Option ids in questionnaire order (unlisted ones last)."""
    order = [str(o) for o in order or []]
    return [o for o in order if o in options] + [o for o in options if o not in order]


def answer_labels(question: dict, skipped: str) -> dict[str, str]:
    """Export code -> answer text (the scale columns for matrix questions)."""
    matrix = question.get("QuestionType") == "Matrix"
    options = question.get("Answers" if matrix else "Choices") or {}
    order = question.get("AnswerOrder" if matrix else "ChoiceOrder")
    recode = question.get("RecodeValues") or {}
    labels = {str(recode.get(o, o)): clean(options[o].get("Display", ""))
              for o in _ordered(options, order)}
    labels[SKIPPED_CODE] = skipped
    return labels


def item_labels(qid: str, question: dict) -> dict[str, str]:
    """Export column (QID_<row id>) -> item text of a matrix question."""
    rows = question.get("Choices") or {}
    return {f"{qid}_{r}": clean(rows[r].get("Display", ""))
            for r in _ordered(rows, question.get("ChoiceOrder"))}


def export_columns(q: Qualtrics, survey_id: str) -> dict[str, str]:
    """Export column (tag, e.g. "SA1_1") -> QID, from a one-response CSV export.

    Row 1 of the export holds the column names, row 3 ``{"ImportId": "QID.._9"}``.
    """
    progress_id = q.start_response_export(survey_id, fmt="csv",
                                          payload_overrides={"limit": 1})
    file_id = q.poll_export_until_complete(survey_id, progress_id)
    with zipfile.ZipFile(io.BytesIO(q.download_export_file(survey_id, file_id))) as zf:
        text = zf.read(zf.namelist()[0]).decode("utf-8-sig")
    names, _, import_ids = list(csv.reader(io.StringIO(text)))[:3]
    return {name: json.loads(i)["ImportId"].split("_")[0]
            for name, i in zip(names, import_ids) if i.startswith("{")}


def resolve_qids(q: Qualtrics, survey_id: str, tags: list[str],
                 cache: Path) -> dict[str, str]:
    """Export tag -> QID for ``tags`` (QIDs map to themselves), via the cache."""
    known = json.loads(cache.read_text()) if cache.is_file() else {}
    missing = [t for t in tags if t not in known and not t.startswith("QID")]
    if missing:
        print(f"Resolving {', '.join(missing)} from a one-response export...")
        columns = export_columns(q, survey_id)
        for tag in missing:
            # The question's own column ("SD1") or its sub-columns ("SA1_1").
            qids = {qid for name, qid in columns.items()
                    if name == tag or name.startswith(tag + "_")}
            qids = [qid for qid in sorted(qids)
                    if q.get_question(survey_id, qid).get("DataExportTag") == tag]
            if len(qids) != 1:
                raise SystemExit(f"{tag}: {len(qids)} matching questions in the survey")
            known[tag] = qids[0]
        cache.write_text(json.dumps(dict(sorted(known.items())), indent=1) + "\n")
    return {t: t if t.startswith("QID") else known[t] for t in tags}


def write_json(path: Path, data: dict) -> str:
    """Write ``data``; return "new", "updated" or "unchanged"."""
    old = json.loads(path.read_text()) if path.is_file() else None
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    return "new" if old is None else "unchanged" if old == data else "updated"
