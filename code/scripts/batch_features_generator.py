from encodings.punycode import T
from polars import col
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
import configparser
import numpy as np

from tqdm.auto import tqdm
tqdm.pandas()

from libs.utils import metrics
from libs.utils.ios import read_zip_with_processors
from libs.qualtrics.client import QualtricsConfig
from libs.qualtrics.client import Qualtrics
from libs.qualtrics import helper

# @TODO: get orcids from respondent without files and without ORCID (eg., from name + affiliation)

######################################################
# FUNCTIONS
######################################################

def process(respondents_fn, data_dir, qualtrics_api_token, qualtrics_data_center, survey_name):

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
    qconfig = QualtricsConfig(api_token=qualtrics_api_token, datacenter=qualtrics_data_center, base_url=None)
    q = Qualtrics(config=qconfig)
    responses, survey_id = helper.get_responses(q, survey_name)

    q_gender = 'QID1214053700'
    q_ethnicity = 'QID1214053706'
    q_country_born = 'QID1214053702'
    q_country_residence = 'QID1214053703'
    q_year_born = 'QID1214053701'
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
    


def create_features(files, files_uploaded={}, additional_features_dict=None):
    # Create processor mapping
    processors = {
        'authors': process_authors,
        'institutions': process_institutions,
        'publications': process_publications
    }

    results_all = []
    for response_id, fn in files.items():
        
        # Read and process zip file
        results = read_zip_with_processors(fn, processors, low_memory=False)

        # Access results
        authors_metadata = results['authors']
        publications_metadata = results['publications']
        
        # info about the affiliations of ego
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
        
        # homophily scores
        more_metadata = additional_features_dict.get(response_id, {}) if additional_features_dict else {}
        
        # @TODO: compute here homophily values

        # Combine all metadata
        obj_data = {'response_id':response_id, 'uploaded_by_user':fn in files_uploaded.values()} | more_metadata
        obj_data = obj_data | authors_metadata | publications_metadata | institutions_metadata 
        results_all.append(obj_data)
    return results_all


def process_authors(df):
    obj_ego = {}
    obj_alter = {}
    EMPTY = ['',None,' ',np.nan]

    # ego info
    try:
        tmp = df.query("relationship.str.contains('ego')", engine='python')
        if tmp.shape[0] > 0:
            tmp = tmp.iloc[0]
            ego_affiliations = set([int(x) for x in set(tmp.affiliations.split(', ')) if x not in EMPTY]) if isinstance(tmp.affiliations, str) else set([])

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
            race_fractions = tmp.inferred_race.value_counts(normalize=True)
            race_diversity_index = metrics.compute_shannon_index(tmp.inferred_race.tolist())
            country_fractions = tmp.last_known_affiliation_country.dropna().value_counts(normalize=True)
            country_diversity = metrics.compute_shannon_index(tmp.last_known_affiliation_country.dropna().tolist())
            
            ego_affiliations = obj_ego.get('ego_affiliations', set())
            
            coauthors_mean_number_affiliations = tmp.affiliations.apply(lambda x: len(set(str(x).split(', '))) if pd.notna(x) else 0).mean()
            
            same_affiliation_as_ego_fraction = tmp.affiliations.apply(lambda x: len(set([int(x) if x not in EMPTY else 0 for x in set(str(x).split(', '))]).intersection(ego_affiliations)) / len(ego_affiliations) if pd.notna(x) and len(ego_affiliations) > 0 else None).dropna()
            
            obj_alter = {'coauthors_number': tmp.shape[0],
                         'coauthors_mean_number_publications': tmp.works_count.mean(),
                         'coauthors_mean_number_citations':	tmp.cited_by_count.mean(),
                         'coauthors_mean_h_index': tmp.h_index.mean(),
                         'coauthors_mean_mean_citedness_2yr': tmp.mean_citedness_2yr.mean(),
                         'coauthors_mean_i10_index': tmp.i10_index.mean(),
                         
                         'coauthors_mean_number_affiliations': coauthors_mean_number_affiliations,
                         'coauthors_same_affiliation_as_ego_fraction': (same_affiliation_as_ego_fraction > 0).sum() / same_affiliation_as_ego_fraction.shape[0] if same_affiliation_as_ego_fraction is not None and same_affiliation_as_ego_fraction.shape[0] > 0 else 0,
                         'coauthors_same_affiliations_as_ego_fraction_min': same_affiliation_as_ego_fraction.min() if same_affiliation_as_ego_fraction is not None and same_affiliation_as_ego_fraction.shape[0] > 0 else 0,
                         'coauthors_same_affiliations_as_ego_fraction_max': same_affiliation_as_ego_fraction.max() if same_affiliation_as_ego_fraction is not None and same_affiliation_as_ego_fraction.shape[0] > 0 else 0,
                         'coauthors_same_affiliations_as_ego_fraction_mean': same_affiliation_as_ego_fraction.mean() if same_affiliation_as_ego_fraction is not None and same_affiliation_as_ego_fraction.shape[0] > 0 else 0,
                         
                         'coauthors_gender_majority': tmp.inferred_gender.mode()[0],
                         'coauthors_gender_fraction_women': gender_fractions.get('female', 0.0) + gender_fractions.get('mostly_female', 0.0),
                         'coauthors_gender_fraction_men': gender_fractions.get('male', 0.0) + gender_fractions.get('mostly_male', 0.0),
                         'coauthors_gender_diversity': gender_diversity_index,
                         
                         'coauthors_ethnicity_majority': tmp.inferred_ethnicity_fullname.mode()[0],
                         'coathors_ethnicity_fraction_eng': ethnicity_fractions.get('eng', 0.0),
                         'coauthors_ethnicity_diversity': ethnicity_diversity_index,

                         'coauthors_race_majority': tmp.inferred_race.mode()[0],
                         'coathors_race_fraction_white': race_fractions.get('white', 0.0),
                         'coauthors_race_diversity': race_diversity_index,
                         
                         'coauthors_country_majority': tmp.last_known_affiliation_country.mode()[0] if tmp.last_known_affiliation_country.dropna().shape[0] > 0 else 0,
                         'coauthors_country_fraction_us': country_fractions.get('US', 0.0),
                         'coathors_country_diversity': country_diversity,
                        }
            
    except Exception as e:
        print(f"Error processing alters: {e}")
        # print(tmp)

        # print('inferred_gender', tmp.inferred_gender)
        # print(tmp.inferred_gender.mode())

        # print('inferred_ethnicity_fullname', tmp.inferred_ethnicity_fullname)
        # print(tmp.inferred_ethnicity_fullname.mode())

        # print('inferred_race', tmp.inferred_race)
        # print(tmp.inferred_race.mode())

        print('last_known_affiliation_country', tmp.last_known_affiliation_country)
        print(tmp.last_known_affiliation_country.mode())

        print('same_affiliation_as_ego_fraction', type(same_affiliation_as_ego_fraction))
        print(same_affiliation_as_ego_fraction)
        print(same_affiliation_as_ego_fraction.shape)
        print(same_affiliation_as_ego_fraction.mode())
        print(same_affiliation_as_ego_fraction.mode()[0])

        # print('\n===========================================\n')

    return obj_ego | obj_alter

def process_institutions(df):
    return df

def process_publications(df):
    
    coauthors = df.authors.apply(lambda x: len(str(x).split(', ')))
    author_position_fractions = df.author_position.value_counts(normalize=True)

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
           'publication_citations_min': df.received_citations.min(),
           'publication_citations_max': df.received_citations.max(),
           'publication_citations_mean': df.received_citations.mean(),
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
    parser.add_argument("--config_fn", type=str, help="Path to config file", default='../../config.conf')

    args = parser.parse_args()

    for key, value in vars(args).items():
        print(f"{key}: {value}")
    
    # config info
    config = configparser.ConfigParser()
    config.read(args.config_fn)
    survey_name = config['qualtrics']['survey_name']

    qualtrics_config = configparser.ConfigParser()
    qualtrics_config.read(config['qualtrics']['config_path'])
    qualtrics_api_token = qualtrics_config['qualtrics']['api_token']
    qualtrics_data_center = qualtrics_config['qualtrics']['data_center']

    # init
    start_time = time.time() 
    process(args.respondents_fn, args.data_dir, qualtrics_api_token, qualtrics_data_center, survey_name)
    end_time = time.time()

    # end
    duration = end_time - start_time  # Calculate total time taken
    print(f"All respondents processed in {duration:.2f} seconds.")
