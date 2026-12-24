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
  python code/scripts_py/batch_qualtrics_codes.py SA1 SA3 SD1 SD2 SD3 SD4 SD7 SD8 SD9
  python code/scripts_py/batch_qualtrics_codes.py SD8 --out-dir /tmp/labels
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.qualtrics.helper import qualtrics_from_config  # noqa: E402
from libs.qualtrics.labels import answer_labels, item_labels, resolve_qids, write_json  # noqa: E402
from libs.survey.questions import skipped_label_default  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import make_parser  # noqa: E402

QUESTION_IDS = "qualtrics_question_ids.json"   # export tag -> QID, in --out-dir


def main():
    ap = make_parser(__doc__)
    ap.add_argument("questions", nargs="+", metavar="TAG",
                    help="question export tags (SD1, SA1, ...) or QIDs")
    ap.add_argument("--config_fn", type=Path, default=paths.ROOT / "config.conf",
                    help="project config with the [qualtrics] section")
    ap.add_argument("--out-dir", type=Path, default=paths.LABELS_DIR)
    ap.add_argument("--skipped-label", help='label of "-99" for every question '
                    '(default: "Do not know" for SA, "No answer" otherwise)')
    args = ap.parse_args()

    q, survey_name, _ = qualtrics_from_config(args.config_fn)
    survey_id = q.find_survey_id_by_name(survey_name)
    print(f"Survey {survey_name!r} ({survey_id})")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    qids = resolve_qids(q, survey_id, args.questions, args.out_dir / QUESTION_IDS)
    for qid in qids.values():
        question = q.get_question(survey_id, qid)
        tag = question.get("DataExportTag", qid)
        skipped = args.skipped_label or skipped_label_default(tag)
        labels = answer_labels(question, skipped)
        out = args.out_dir / f"{tag}.json"
        print(f"{tag} ({qid}): {len(labels) - 1} answers -> {out} [{write_json(out, labels)}]")
        if question.get("QuestionType") == "Matrix":
            items = item_labels(qid, question)
            out = args.out_dir / f"{tag}_items.json"
            print(f"{tag} ({qid}): {len(items)} items -> {out} [{write_json(out, items)}]")


if __name__ == "__main__":
    main()
