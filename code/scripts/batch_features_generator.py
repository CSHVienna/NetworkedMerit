from libs.utils.runlog import tee_stdout_stderr_to_file
tee_stdout_stderr_to_file()

######################################################
# DEPENDENCIES
######################################################
import os
import time
import glob
import pandas as pd
import argparse

from tqdm.auto import tqdm
tqdm.pandas()

from libs.utils import metrics
from libs.utils.ios import read_zip_with_processors

######################################################
# FUNCTIONS
######################################################

def process(respondents_fn, data_dir):

    # 1. Load files
    files_uploaded = glob.glob(os.path.join(data_dir, 'qualtrics_uploaded_files', '*', 'anonymized_network.zip'))
    files_uploaded = {fn.split('/')[-2]:fn for fn in files_uploaded}

    files_generated = glob.glob(os.path.join(data_dir, 'openalex_metadata',  'R_*.zip'))
    files_generated = {fn.split('/')[-1].replace('.zip',''):fn for fn in files_generated}

    files = files_uploaded.copy()
    files.update(files_generated)

    print(f"Total respondents with files: {len(files)} (uploaded: {len(files_uploaded)}, generated: {len(files_generated)})")

    # 2. Read respondents file and enrich with OpenAlex IDs
    results_all = create_features(files, files_uploaded)
    df_metadata = pd.DataFrame(results_all).set_index('response_id')

    # 3. Merge features to respondents file
    df_respondents = pd.read_csv(respondents_fn, sep=';')
    df_respondents.set_index('response_id', inplace=True)
    df_metadata_final = df_respondents.join(df_metadata, how='outer')

    # 4. Save final metadata file
    fn = respondents_fn.replace('.csv', '_and_network.csv')
    df_metadata_final.to_csv(fn, sep=';')

    # 5. Summary
    print("=== Summary ===")
    print(f"Total respondents: {df_respondents.shape[0]}")
    tmp = df_metadata_final.query("@pd.notna(coauthors_number) and uploaded_by_user == True")
    print(f"Number of respondents with uploaded files: {tmp.shape[0]}")
    tmp = df_metadata_final.query("@pd.notna(coauthors_number) and uploaded_by_user == False")
    print(f"Number of respondents with generated files: {tmp.shape[0]}")
    


def create_features(files, files_uploaded={}):
    # Create processor mapping
    processors = {
        'authors': process_authors,
        'institutions': process_institutions,
        'publications': process_publications
    }

    results_all = []
    for response_id, fn in files.items():
        
        # Read and process zip file
        results = read_zip_with_processors(fn, processors)

        # Access results
        authors_metadata = results['authors']
        publications_metadata = results['publications']
        
        institutions_df = results['institutions']
        institutions_df_ego = institutions_df.set_index('id').loc[list(authors_metadata.get('ego_affiliations', []))]
        institutions_metadata = {'affiliation_number_citations_min': institutions_df_ego.cited_by_count.min(),
                                'affiliation_number_citations_max': institutions_df_ego.cited_by_count.max(),
                                'affiliation_number_citations_mean': institutions_df_ego.cited_by_count.mean(),

                                'affiliation_hindex_min': institutions_df_ego.h_index.min(),
                                'affiliation_hindex_max': institutions_df_ego.h_index.max(),
                                'affiliation_hindex_mean': institutions_df_ego.h_index.mean(),

                                'affiliation_number_publications_min': institutions_df_ego.works_count.min(),
                                'affiliation_number_publications_max': institutions_df_ego.works_count.max(),
                                'affiliation_number_publications_mean': institutions_df_ego.works_count.mean(),

                                'affiliation_type_diversity': metrics.compute_shannon_index(institutions_df_ego.type.tolist()),
                                }
        obj_data = {'response_id':response_id, 'uploaded_by_user':fn in files_uploaded.values()} | authors_metadata | publications_metadata | institutions_metadata
        results_all.append(obj_data)
    return results_all


def process_authors(df):
    obj_ego = {}
    obj_alter = {}

    # ego info
    try:
        tmp = df.query("relationship.str.contains('ego')", engine='python')
        if tmp.shape[0] > 0:
            tmp = tmp.iloc[0]
            ego_affiliations = [int(x) for x in set(tmp.affiliations.split(', '))] if isinstance(tmp.affiliations, str) else []

            obj_ego = {'ego_id': tmp.id,
                       'ego_number_publications': tmp.works_count,
                        'ego_number_citations':	tmp.cited_by_count,
                        'ego_h_index': tmp.h_index,
                        'ego_mean_citedness_2yr': tmp.mean_citedness_2yr,
                        'ego_i10_index': tmp.i10_index,
                        'ego_affiliations': ego_affiliations,
                        'ego_last_known_affiliation_country': tmp.last_known_affiliation_country,
                        'ego_inferred_race': tmp.inferred_race,
                        'ego_inferred_ethnicity_firstname': tmp.inferred_ethnicity_firstname,
                        'ego_inferred_ethnicity_lastname': tmp.inferred_ethnicity_lastname,
                        'ego_inferred_ethnicity_fullname': tmp.inferred_ethnicity_fullname,
                        'ego_inferred_gender': tmp.inferred_gender,
                        }
    except Exception as e:
        print(f"Error processing ego: {e}")

    # alter info
    try:
        tmp = df.query("~relationship.str.contains('coauthor') and ~relationship.str.contains('ego')", engine='python')

        if tmp.shape[0] > 0:
            gender_fractions = tmp.inferred_gender.value_counts(normalize=True)
            gender_diversity_index = metrics.compute_shannon_index(tmp.inferred_gender.tolist())
            ethnicity_fractions = tmp.inferred_ethnicity_fullname.value_counts(normalize=True)
            ethnicity_diversity_index = metrics.compute_shannon_index(tmp.inferred_ethnicity_fullname.tolist())
            country_fractions = tmp.last_known_affiliation_country.value_counts(normalize=True)
            country_diversity = metrics.compute_shannon_index(tmp.last_known_affiliation_country.tolist())
            
            ego_affiliations = obj_ego.get('affiliations', set())
            same_affiliation_as_ego_fraction = pd.Series([None if len(ego_affiliations) == 0 else len(set(str(row.affiliations).split(', ')).intersection(ego_affiliations)) / len(ego_affiliations)  for id, row in tmp.iterrows()])
            
            obj_alter = {'coauthors_number': tmp.shape[0],
                         'coauthors_mean_number_publications': tmp.works_count.mean(),
                         'coauthors_mean_number_citations':	tmp.cited_by_count.mean(),
                         'coauthors_mean_h_index': tmp.h_index.mean(),
                         'coauthors_mean_mean_citedness_2yr': tmp.mean_citedness_2yr.mean(),
                         'coauthors_mean_i10_index': tmp.i10_index.mean(),
                         
                         'coauthors_mean_number_affiliations': tmp.affiliations.apply(lambda x: len(x) if isinstance(x, list) else 0).mean(),
                         'coauthors_same_affiliation_as_ego_fraction': (same_affiliation_as_ego_fraction > 0).sum() / same_affiliation_as_ego_fraction.shape[0],
                         'coauthors_same_affiliations_as_ego_fraction_min': same_affiliation_as_ego_fraction.min(),
                         'coauthors_same_affiliations_as_ego_fraction_max': same_affiliation_as_ego_fraction.max(),
                         'coauthors_same_affiliations_as_ego_fraction_mean': same_affiliation_as_ego_fraction.mean(),
                         
                         'coauthors_gender_majority': tmp.inferred_gender.mode()[0],
                         'coauthors_gender_fraction_women': gender_fractions.get('female', 0.0) + gender_fractions.get('mostly_female', 0.0),
                         'coauthors_gender_fraction_men': gender_fractions.get('male', 0.0) + gender_fractions.get('mostly_male', 0.0),
                         'coauthors_gender_diversity': gender_diversity_index,
                         
                         'coauthors_ethnicity_majority': tmp.inferred_ethnicity_fullname.mode()[0],
                         'coathors_ethnicity_fraction_eng': ethnicity_fractions.get('eng', 0.0),
                         'coauthors_ethnicity_diversity': ethnicity_diversity_index,
                         
                         'coauthors_country_majority': tmp.last_known_affiliation_country.mode()[0],
                         'coauthors_country_fraction_us': country_fractions.get('US', 0.0),
                         'coathors_country_diversity': country_diversity,
                        }
            
    except Exception as e:
        print(f"Error processing alters: {e}")

    return obj_ego | obj_alter

def process_institutions(df):
    return df

def process_publications(df):
    
    coauthors = df.authors.apply(lambda x: len(x) if isinstance(x, list) else 0)
    author_position_fractions = df.author_position.value_counts(normalize=True)
    citations = df.received_citations.apply(lambda x: len(x) if isinstance(x, list) else 0)

    obj = {'publication_date_oldest': df.publication_date.min(),
           'publication_date_newest': df.publication_date.max(),
           'publication_years_span': df.publication_date.max() - df.publication_date.min(),
           'publication_type_diversity': metrics.compute_shannon_index(df.type_crossref.tolist()),
           'publication_fraction_openaccess': df.open_access.mean(),
           'publication_coauthors_number_min': coauthors.min(),
           'publication_coauthors_number_max': coauthors.max(),
           'publication_coauthors_number_mean': coauthors.mean(),
           'publication_author_position_fraction_first': author_position_fractions.get('first', 0),
           'publication_author_position_fraction_middle': author_position_fractions.get('middle', 0),
           'publication_author_position_fraction_last': author_position_fractions.get('last', 0),
           'publication_citations_min': citations.min(),
           'publication_citations_max': citations.max(),
           'publication_citations_mean': citations.mean(),
           'publication_countries_distinct_count_min': df.countries_distinct_count.min(),
           'publication_countries_distinct_count_max': df.countries_distinct_count.max(),
           'publication_countries_distinct_count_mean': df.countries_distinct_count.mean(),
           'publication_institutions_distinct_count_min': df.institutions_distinct_count.min(),
           'publication_institutions_distinct_count_max': df.institutions_distinct_count.max(),
           'publication_institutions_distinct_count_mean': df.institutions_distinct_count.mean(),
    }

    return obj




######################################################
# MAIN
######################################################

if __name__ == "__main__":

    parser = argparse.ArgumentParser(description='Generating zip files with OpenAlex data.')
    parser.add_argument('--respondents_fn', type=str, help='Path to the respondents file with openalex ids (eg., ../../data/survey/respondents/ids.csv)', required=True)
    parser.add_argument('--data_dir', type=str, help='Path (root) to the zip files directory (eg., ../../data/survey/)', required=True)
    
    args = parser.parse_args()

    for key, value in vars(args).items():
        print(f"{key}: {value}")
    
    start_time = time.time() 
    process(args.respondents_fn, args.data_dir)
    end_time = time.time()

    duration = end_time - start_time  # Calculate total time taken
    print(f"All respondents processed in {duration:.2f} seconds.")
