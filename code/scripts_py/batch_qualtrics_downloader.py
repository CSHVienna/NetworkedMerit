#!/usr/bin/env python3
"""Download the files respondents uploaded to the survey (Qualtrics API).

Each response's files go to <out-dir>/<response id>/; responses whose folder
already holds a file are skipped. Qualtrics access comes from --config_fn
([qualtrics] survey_name, file_upload_tag and config_path, the file holding
api_token and data_center). Output is also logged to code/scripts_py/logs/.

Example (from the repository root):
  python code/scripts_py/batch_qualtrics_downloader.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.qualtrics.helper import get_responses, qualtrics_from_config  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import make_parser  # noqa: E402
from libs.utils.ios import ensure_dir  # noqa: E402
from libs.utils.runlog import tee_stdout_stderr_to_file  # noqa: E402


def download(config_fn: Path, output_folder: Path) -> None:
    """Download every not-yet-downloaded uploaded file of the survey."""
    output_folder = ensure_dir(output_folder)
    q, survey_name, file_upload_tag = qualtrics_from_config(config_fn)
    responses, survey_id = get_responses(q, survey_name)

    # responses already downloaded (a folder with at least one file) are skipped
    responses_to_skip = {sub.name for sub in output_folder.iterdir()
                         if sub.is_dir() and any(p.is_file() for p in sub.iterdir())}
    print(f"Skipping {len(responses_to_skip)} responses that have already been downloaded.")
    print(f"Will download files for {len(responses) - len(responses_to_skip)} responses.")

    n = q.save_uploaded_files_by_response_id(
        survey_id=survey_id,
        responses=responses,
        reponses_to_skip=responses_to_skip,
        export_tag=file_upload_tag or "fileUpload",
        out_dir=output_folder,
    )
    print(f"Saved {n} uploaded files to {output_folder.resolve()}")


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--config_fn", type=Path, default=paths.ROOT / "config.conf",
                    help="project config with the [qualtrics] section (default: %(default)s)")
    ap.add_argument("--out-dir", type=Path, default=paths.SURVEY_DIR / "qualtrics_uploaded_files",
                    help="folder for the uploaded files (default: %(default)s)")
    ap.add_argument("--log-dir", type=Path, default=paths.CODE_DIR / "scripts_py" / "logs",
                    help="folder for the run log (default: %(default)s)")
    args = ap.parse_args()
    tee_stdout_stderr_to_file(args.log_dir)
    download(args.config_fn, args.out_dir)


if __name__ == "__main__":
    main()
