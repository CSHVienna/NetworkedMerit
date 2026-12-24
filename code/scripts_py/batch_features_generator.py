#!/usr/bin/env python3
"""Features of the respondents' academic networks (OpenAlex), joined to the
respondents file.

Reads the network zip files uploaded by respondents
(<data-dir>/qualtrics_uploaded_files/<response id>/anonymized_network.zip) and
the ones generated from OpenAlex
(<data-dir>/respondents_metadata/openalex_anonymized_networks/R_*.zip; these
win when both exist), adds some survey answers fetched from Qualtrics, and
writes <respondents_fn stem>_and_network.csv next to --respondents_fn.
Output is also logged to code/scripts_py/logs/.

Example (from the repository root):
  python code/scripts_py/batch_features_generator.py \\
      --respondents_fn data/survey/respondents_metadata/respondent_orcid_scholar_data_v3_with_openalex_ids.csv
"""

import glob
import os
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.openalex.features import create_features  # noqa: E402
from libs.qualtrics.helper import get_responses, qualtrics_from_config  # noqa: E402
from libs.survey.questions import QUALTRICS_COLUMNS  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import make_parser  # noqa: E402
from libs.utils.runlog import tee_stdout_stderr_to_file  # noqa: E402


def process(respondents_fn, data_dir, config_fn):
    """Features of every respondent with a network file, joined to ``respondents_fn``
    and saved next to it as <respondents_fn>_and_network.csv."""

    # 1. Load files
    files_uploaded = glob.glob(os.path.join(data_dir, 'qualtrics_uploaded_files', '*', 'anonymized_network.zip'))
    files_uploaded = {fn.split('/')[-2]:fn for fn in files_uploaded}

    files_generated = glob.glob(os.path.join(data_dir, 'respondents_metadata', 'openalex_anonymized_networks',  'R_*.zip'))
    files_generated = {fn.split('/')[-1].replace('.zip',''):fn for fn in files_generated}

    repeated = set(files_generated.keys()).intersection(set(files_uploaded.keys()))
    files = files_uploaded.copy()
    files.update(files_generated) # we keep the generated files in case of repetition

    print(f"Total respondents with files (now): {len(files)} (uploaded: {len(files_uploaded)}, generated: {len(files_generated)})")

    # 2. Add additional features provided by the respondent (eg. gender, ethinicty, country) - for both people who uploaded their files and those we generated
    q, survey_name, _ = qualtrics_from_config(config_fn)
    responses, survey_id = get_responses(q, survey_name)

    q_gender = QUALTRICS_COLUMNS['SD1']
    q_ethnicity = QUALTRICS_COLUMNS['SD7']
    q_country_born = QUALTRICS_COLUMNS['SD3']
    q_country_residence = QUALTRICS_COLUMNS['SD4']
    q_year_born = QUALTRICS_COLUMNS['SD2']
    questions = [q_gender, q_ethnicity, q_country_born, q_country_residence, q_year_born]
    question_mapping = {q_gender: 'provided_gender', q_ethnicity: 'provided_ethnicity', q_country_born: 'provided_country_born', q_country_residence: 'provided_country_residence', q_year_born: 'provided_year_born'}
    additional_features_dict = q.get_answers_from_questions(responses=responses, questions=questions, kind='labels', question_mapping=question_mapping)
    print(f"Additional features extracted for {len(additional_features_dict)} respondents from Qualtrics.")
    
    # 3. Read respondents file and enrich with OpenAlex IDs
    results_all = create_features(files, files_uploaded, additional_features_dict=additional_features_dict)
    df_metadata = pd.DataFrame(results_all).set_index('response_id')
    df_metadata.drop(columns=['ego_affiliations'], inplace=True)
    print(f"Metadata (respondents with features) shape: {df_metadata.shape}")

    # 4. Merge features to respondents file
    # respondents includes only those with name or urls,
    # metadata include them as well as those who uploaded their files
    df_respondents = pd.read_csv(respondents_fn, sep=';', low_memory=False)
    df_respondents.set_index('response_id', inplace=True)
    df_metadata_final = df_respondents.join(df_metadata, how='outer') 

    # 5. Save final metadata file
    fn = respondents_fn.replace('.csv', '_and_network.csv')
    df_metadata_final.drop(columns=['ego_id']).to_csv(fn, sep=';')

    # 6. Summary
    print("=== Summary ===")
    print(f"Total respondents: {df_metadata_final.shape[0]}")
    print(f"- Number of respondents with either name, GSholar or ORCID (Bence's file): {df_respondents.shape[0]}")
    print(f"- Number of respondents with metadata from files (either uploads or genereated by us): {df_metadata.shape[0]}).")
    print("-" * 100)
    print(f"- Number of repeated respondents (both uploaded and generated files): {len(repeated)} (we keep generated in such cases)")
    tmp = df_metadata_final.query("@pd.notna(ego_id) and uploaded_by_user == True")
    print(f"- Updated number of respondents with uploaded files: {tmp.shape[0]}")
    tmp = df_metadata_final.query("@pd.notna(ego_id) and uploaded_by_user == False")
    print(f"- Updated number of respondents with generated files: {tmp.shape[0]}")


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--respondents_fn", type=str, required=True,
                    help="respondents file with OpenAlex ids (';'-separated)")
    ap.add_argument("--data_dir", type=str, default=str(paths.SURVEY_DIR),
                    help="root of the network zip files (default: %(default)s)")
    ap.add_argument("--config_fn", type=str, default=str(paths.ROOT / "config.conf"),
                    help="project config with the [qualtrics] section (default: %(default)s)")
    ap.add_argument("--log-dir", type=Path, default=paths.CODE_DIR / "scripts_py" / "logs",
                    help="folder for the run log (default: %(default)s)")
    args = ap.parse_args()
    tee_stdout_stderr_to_file(args.log_dir)
    for key, value in vars(args).items():
        print(f"{key}: {value}")

    start_time = time.time()
    process(args.respondents_fn, args.data_dir, args.config_fn)
    print(f"All respondents processed in {time.time() - start_time:.2f} seconds.")


if __name__ == "__main__":
    main()
