#!/usr/bin/env python3
"""Find respondents in OpenAlex and build their anonymized network files.

Looks up the OpenAlex id of every respondent in --respondents_fn (by ORCID, else
by name; saved once as <stem>_with_openalex_ids.csv next to it) and writes one
zip file of CSVs per respondent to --output_dir from the local OpenAlex
database. Settings ([OpenAlexAPI], [OpenAlexDB]) come from --config_fn. Output
is also logged to code/scripts_py/logs/.

Example (from the repository root):
  python code/scripts_py/batch_openalex_data_extraction.py \\
      --respondents_fn data/survey/respondents_metadata/respondent_orcid_scholar_data_v3.csv \\
      --output_dir data/survey/respondents_metadata/openalex_anonymized_networks/
"""

import ast
import configparser
import os
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <root>/code
from libs.openalex.respondents import enrich_df_parallel, generate_zip_files  # noqa: E402
from libs.utils import paths  # noqa: E402
from libs.utils.cli import make_parser  # noqa: E402
from libs.utils.runlog import tee_stdout_stderr_to_file  # noqa: E402


def process(config_fn, respondents_fn, cache_dir, output_dir, njobs):
    """Look up the respondents' OpenAlex ids (once; saved as
    <respondents_fn stem>_with_openalex_ids.csv) and build their network files."""
    # Config
    config = configparser.ConfigParser()
    config.read(config_fn)
    email_addresses_team = ast.literal_eval(config['OpenAlexAPI']['email_addresses_team'])
    db_name = config['OpenAlexDB']['db_name']
    memory = int(config['OpenAlexDB']['memory'])
    threads = int(config['OpenAlexDB']['threads'])
    max_publications_seq = int(config['OpenAlexDB']['max_publications_seq'])

    fn_metadata = respondents_fn.replace('.csv', '_with_openalex_ids.csv')
    if os.path.exists(fn_metadata):
        # 1. read respondents ids
        df_respondents_ids = pd.read_csv(fn_metadata, sep=';')
        print(f"Metadata file already exists with {df_respondents_ids.shape[0]} respondents and {df_respondents_ids.shape[1]} features.")

    else: 
        # 1. read respondents ids
        df_respondents_ids = pd.read_csv(respondents_fn, sep=';')
        print(f"Number of respondents: {df_respondents_ids.shape[0]} with {df_respondents_ids.shape[1]} features.")
        
        # 2. prepare respondents ids
        df_respondents_ids.rename(columns={'name':'provided_name'}, inplace=True)
        df_respondents_ids.loc[:, 'name'] = df_respondents_ids.apply(lambda row: row['provided_name'] if pd.notna(row['provided_name']) else row['scholar_name'] if pd.notna(row['scholar_name']) else None, axis=1)
        
        # 3. lookup OpenAlex IDs
        df_respondents_ids = enrich_df_parallel(df_respondents_ids, 
                                                email_addresses_team=email_addresses_team, 
                                                cache_dir=cache_dir, max_workers=njobs)

        # 4. save metadata
        print(f"After OpenAlex lookup: {df_respondents_ids.shape[0]} respondents with {df_respondents_ids.shape[1]} features")
        df_respondents_ids.to_csv(fn_metadata, sep=';', index=False)
        print(f"Metadata file saved to {fn_metadata}")

    # 5. generate zip files
    generate_zip_files(df_respondents_ids, db_name, memory, threads, max_publications_seq, output_dir)


def main():
    ap = make_parser(__doc__)
    ap.add_argument("--config_fn", type=str, default=str(paths.ROOT / "config.conf"),
                    help="project config with [OpenAlexAPI] and [OpenAlexDB] (default: %(default)s)")
    ap.add_argument("--respondents_fn", type=str, required=True,
                    help="respondents file (';'-separated)")
    ap.add_argument("--cache_dir", type=str, default=str(paths.DATA_DIR / "cache" / "openalex-search-by-name"),
                    help="cache of the OpenAlex API searches (default: %(default)s)")
    ap.add_argument("--output_dir", type=str, required=True,
                    help="folder for the network zip files")
    ap.add_argument("--njobs", type=int, default=12, help="parallel API lookups")
    ap.add_argument("--log-dir", type=Path, default=paths.CODE_DIR / "scripts_py" / "logs",
                    help="folder for the run log (default: %(default)s)")
    args = ap.parse_args()
    tee_stdout_stderr_to_file(args.log_dir)
    for key, value in vars(args).items():
        print(f"{key}: {value}")

    start_time = time.time()
    process(args.config_fn, args.respondents_fn, args.cache_dir, args.output_dir, args.njobs)
    print(f"All respondents processed in {time.time() - start_time:.2f} seconds.")


if __name__ == "__main__":
    main()
