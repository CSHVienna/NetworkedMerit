from libs.utils.runlog import tee_stdout_stderr_to_file
tee_stdout_stderr_to_file()

######################################################
# DEPENDENCIES
######################################################
import os
import re
import time
import configparser
import pandas as pd
import argparse
from functools import partial
from concurrent.futures import ThreadPoolExecutor, as_completed

from tqdm.auto import tqdm
tqdm.pandas()

from libs.openalex.api import OpenAlex
from libs.openalex import db as OpenAlexDB

######################################################
# CONSTANTS
######################################################

IDS_TO_IGNORE_TOO_LARGE = ['A5052674132', 'A5034820453', 'A5082119102']

######################################################
# FUNCTIONS
######################################################

def process(config_fn, respondents_fn, cache_dir, output_dir, njobs):

    # Config
    config = configparser.ConfigParser()
    config.read(config_fn)
    email_addresses_team = eval(config['OpenAlexAPI']['email_addresses_team'])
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

        print(f"After OpenAlex lookup: {df_respondents_ids.shape[0]} respondents with {df_respondents_ids.shape[1]} features")
        df_respondents_ids.to_csv(fn_metadata, sep=';', index=False)
        print(f"Metadata file saved to {fn_metadata}")

    # 3. generate zip files
    generate_zip_files(df_respondents_ids, db_name, memory, threads, max_publications_seq, output_dir)


def generate_zip_files(df_respondents_ids, db_name, memory, threads, max_publications_seq, output_dir):

    data = df_respondents_ids.query("~openalex_id.isna()").copy()
    print(f">>>Number of respondents with OpenAlex ID: {data.shape[0]}<<<")

    done = 0
    skipped = 0
    for id, row in data.iterrows():

        if os.path.exists(os.path.join(output_dir, f"{row['response_id']}.zip")):
            print(f"Skipping {row['response_id']}")
            skipped += 1
            continue

        try:
            if row.openalex_id in IDS_TO_IGNORE_TOO_LARGE:
                print(f"Skipping {row['response_id']} with OpenAlex ID {row.openalex_id} (too large)")
                skipped += 1
                continue
            
            oaid_hash = OpenAlexDB.get_hash(row.openalex_id)
            
            OpenAlexDB.create_zip_file(oaid=row.openalex_id, oaid_hash=oaid_hash,
                                    db_name=db_name, memory=memory, threads=threads, 
                                    max_publications_seq=max_publications_seq,
                                    filename=row['response_id'],
                                    output_dir=output_dir)
            done += 1
        except Exception as e:
            print(f"Error processing {row['response_id']} with OpenAlex ID {row.openalex_id}: {e}")
            
        
    print("===================================")
    print(f"Done: {done}, Skipped: {skipped}, Total processed: {done + skipped}, Total OpenAlex IDs: {data.shape[0]}")
    

def lookup_openalex_id(row, email_addresses_team, cache_dir) -> dict:
    
    isnamena = not pd.notna(row.name)
    fullname = None if isnamena else row.name
    fullname = None if isnamena else re.sub(r"[,.]", "", fullname) 
    fullname = None if isnamena else re.sub(r"\s+", " ", fullname).strip()
    orcid = row.orcid_url if pd.notna(row.orcid_url) else None
    
    if orcid:
        oa = OpenAlex(orcid=orcid, 
                emails_admin=email_addresses_team,
                cache_dir=cache_dir)
    elif fullname:
        oa = OpenAlex(fullname=fullname, 
                    emails_admin=email_addresses_team,
                    cache_dir=cache_dir)
    else:
        return {'search_type':None, 'nresults':None,'openalex_url':None, 'openalex_id':None, 'status':'no_input'}
    
    results, status = oa.search()

    if status in [OpenAlex.NAMES_OK, OpenAlex.ORCID_OK]:
        nresults = results.get('meta', {}).get('count', 0)
        if nresults == 0:
            # nothing to do
            oaid_url = None
        elif nresults == 1:
            # extract openalex id
            oaid_url = results.get('results', [])[0].get('id',None)
        else:
            # To do later: desambiguate
            oaid_url = None
    else:
        nresults = None
        oaid_url = None
            
    oaid = oaid_url.replace(OpenAlex.OA_URL_PREFIX, '') if oaid_url else None
    return {'search_type':'name', 'nresults':nresults,'openalex_url':oaid_url, 'openalex_id':oaid, 'status':'ok'}


def enrich_df_parallel(df: pd.DataFrame, email_addresses_team, cache_dir, max_workers: int = 20) -> pd.DataFrame:
    rows = list(df.itertuples(index=False, name="row"))
    results = [None] * len(rows)

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        fut_to_i = {ex.submit(lookup_openalex_id, rows[i], email_addresses_team, cache_dir): i for i in range(len(rows))}
        for fut in tqdm(as_completed(fut_to_i), total=len(fut_to_i)):
            i = fut_to_i[fut]
            try:
                results[i] = fut.result()
            except Exception as e:
                # keep going; record the failure
                results[i] = {'search_type':None, 'nresults':None,'openalex_url':None, 'openalex_id':None, 'status':'error'}

    new_cols = pd.DataFrame(results, index=df.index)
    return df.join(new_cols)


######################################################
# MAIN
######################################################

if __name__ == "__main__":

    parser = argparse.ArgumentParser(description='Generating zip files with OpenAlex data.')
    parser.add_argument('--config_fn', type=str, help='Path to the config file (eg., ../../../config.conf)', required=True)
    parser.add_argument('--respondents_fn', type=str, help='Path to the respondents file (eg., ../../data/survey/respondents/ids.csv)', required=True)
    parser.add_argument('--cache_dir', type=str, help='Path to the cache directory (eg., ../../data/cache)', required=True)
    parser.add_argument('--output_dir', type=str, help='Path to the output directory (eg., ../../data/survey/respondents/openalex)', required=True)
    parser.add_argument('--njobs', type=int, help='Number of parallel jobs to run', required=False, default=12)

    args = parser.parse_args()

    for key, value in vars(args).items():
        print(f"{key}: {value}")
    
    start_time = time.time() 
    process(args.config_fn, args.respondents_fn, args.cache_dir, args.output_dir, args.njobs)
    end_time = time.time()

    duration = end_time - start_time  # Calculate total time taken
    print(f"All respondents processed in {duration:.2f} seconds.")
