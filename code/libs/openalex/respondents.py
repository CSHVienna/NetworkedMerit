"""Find the respondents in OpenAlex and build their anonymized network files.

Used by code/scripts_py/batch_openalex_data_extraction.py.
"""

import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
from tqdm.auto import tqdm

from libs.openalex import db as OpenAlexDB
from libs.openalex.api import OpenAlex


def generate_zip_files(df_respondents_ids, db_name, memory, threads, max_publications_seq, output_dir):
    """Network zip file <output_dir>/<response_id>.zip of every respondent with an
    OpenAlex id (existing files are skipped)."""
    data = df_respondents_ids.query("~openalex_id.isna()").copy()
    print(f">>>Number of respondents with OpenAlex ID: {data.shape[0]}<<<")

    done = 0
    skipped = 0
    for _, row in data.iterrows():

        if os.path.exists(os.path.join(output_dir, f"{row['response_id']}.zip")):
            print(f"Skipping {row['response_id']}")
            skipped += 1
            continue

        try:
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
    """OpenAlex id of a respondent, searched by ORCID or else by name (unique hits only)."""
    isnamena = not pd.notna(row.name)
    fullname = None if isnamena else row.name
    fullname = None if isnamena else re.sub(r"[,.]", "", fullname) 
    fullname = None if isnamena else re.sub(r"\s+", " ", fullname).strip()
    orcid = row.orcid_url if pd.notna(row.orcid_url) else None
    
    if orcid:
        oa = OpenAlex(orcid=orcid, 
                emails_admin=email_addresses_team,
                cache_dir=cache_dir)
        search_type = 'orcid'
    elif fullname:
        oa = OpenAlex(fullname=fullname, 
                    emails_admin=email_addresses_team,
                    cache_dir=cache_dir)
        search_type = 'name'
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
    return {'search_type':search_type, 'nresults':nresults,'openalex_url':oaid_url, 'openalex_id':oaid, 'status':'ok'}


def enrich_df_parallel(df: pd.DataFrame, email_addresses_team, cache_dir, max_workers: int = 20) -> pd.DataFrame:
    """``df`` with the `lookup_openalex_id` columns, looked up in parallel threads."""
    rows = list(df.itertuples(index=False, name="row"))
    results = [None] * len(rows)

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        fut_to_i = {ex.submit(lookup_openalex_id, rows[i], email_addresses_team, cache_dir): i for i in range(len(rows))}
        for fut in tqdm(as_completed(fut_to_i), total=len(fut_to_i)):
            i = fut_to_i[fut]
            try:
                results[i] = fut.result()
            except Exception:
                # keep going; record the failure
                results[i] = {'search_type':None, 'nresults':None,'openalex_url':None, 'openalex_id':None, 'status':'error'}

    new_cols = pd.DataFrame(results, index=df.index)
    return df.join(new_cols)
