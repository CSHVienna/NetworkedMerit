#!/usr/bin/env python3
"""Write the answer-code labels of survey questions from the Qualtrics API.

For each question (export tag as in the questionnaire, e.g. SD1, SA1, or its
QID) writes <out-dir>/<tag>.json: answer code in the response export ->
answer text, in questionnaire order, plus "-99" (seen but not answered).
Matrix questions (e.g. SA1) also get <tag>_items.json: export column
(QID_<row>) -> item text. These are the files libs.survey.descriptives reads.

The survey is too large for the full survey definition (Qualtrics caps API
responses at 16 MB), so questions are fetched one by one by QID. Tags are
resolved to QIDs from the headers of a one-response CSV export (~1-2 min) and
kept in <out-dir>/qualtrics_question_ids.json; the export only runs again
for tags missing there.

Codes are the recode values when set in Qualtrics, else the choice ids.
"-99" is "Do not know" for SA questions and "No answer" otherwise, unless
--skipped-label is given.

Qualtrics access as in batch_qualtrics_downloader.py: config.conf [qualtrics]
gives survey_name and config_path (the file holding api_token, data_center).

Examples:
  python code/scripts/batch_qualtrics_codes.py SA1 SA3 SD1 SD2 SD3 SD4 SD7 SD8 SD9
  python code/scripts/batch_qualtrics_codes.py SD8 --out-dir /tmp/labels
"""

from __future__ import annotations

import argparse
import configparser
import csv
import html
import io
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # <root>/code/scripts/this_file.py
sys.path.insert(0, str(ROOT / "code"))
from libs.qualtrics.client import Qualtrics, QualtricsConfig  # noqa: E402

LABELS_DIR = ROOT / "data" / "survey" / "labels"
QUESTION_IDS = "qualtrics_question_ids.json"   # export tag -> QID, in --out-dir
SKIPPED_CODE = "-99"
# "-99" label per question family (default: "No answer"), as in plot_survey_descriptives.py.
SKIPPED = {"SA": "Do not know"}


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


def qualtrics_from_config(config_fn: Path) -> tuple[Qualtrics, str]:
    config = configparser.ConfigParser()
    config.read(config_fn)
    qualtrics_config = configparser.ConfigParser()
    qualtrics_config.read(config["qualtrics"]["config_path"])
    q = Qualtrics(config=QualtricsConfig(
        api_token=qualtrics_config["qualtrics"]["api_token"],
        datacenter=qualtrics_config["qualtrics"]["data_center"]))
    return q, config["qualtrics"]["survey_name"]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("questions", nargs="+", metavar="TAG",
                    help="question export tags (SD1, SA1, ...) or QIDs")
    ap.add_argument("--config_fn", type=Path, default=ROOT / "config.conf",
                    help="project config with the [qualtrics] section")
    ap.add_argument("--out-dir", type=Path, default=LABELS_DIR)
    ap.add_argument("--skipped-label", help='label of "-99" for every question '
                    '(default: "Do not know" for SA, "No answer" otherwise)')
    args = ap.parse_args()

    q, survey_name = qualtrics_from_config(args.config_fn)
    survey_id = q.find_survey_id_by_name(survey_name)
    print(f"Survey {survey_name!r} ({survey_id})")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    qids = resolve_qids(q, survey_id, args.questions, args.out_dir / QUESTION_IDS)
    for qid in qids.values():
        question = q.get_question(survey_id, qid)
        tag = question.get("DataExportTag", qid)
        skipped = args.skipped_label or SKIPPED.get(tag[:2], "No answer")
        labels = answer_labels(question, skipped)
        out = args.out_dir / f"{tag}.json"
        print(f"{tag} ({qid}): {len(labels) - 1} answers -> {out} [{write_json(out, labels)}]")
        if question.get("QuestionType") == "Matrix":
            items = item_labels(qid, question)
            out = args.out_dir / f"{tag}_items.json"
            print(f"{tag} ({qid}): {len(items)} items -> {out} [{write_json(out, items)}]")


if __name__ == "__main__":
    main()
