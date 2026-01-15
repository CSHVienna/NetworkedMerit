from libs.utils.runlog import tee_stdout_stderr_to_file
tee_stdout_stderr_to_file()

######################################################
# DEPENDENCIES
######################################################
import argparse
import configparser
from pathlib import Path

from libs.qualtrics.client import QualtricsConfig
from libs.qualtrics.client import Qualtrics
from libs.qualtrics import helper
from libs.utils import ios

######################################################
# FUNCTIONS
######################################################
def main(survey_name: str, api_token: str, output_folder: str, data_center: str, file_upload_tag: str = "fileUpload"):
    """
    Main function to download Qualtrics survey files.
    
    Args:
        survey_name: Name of the survey
        api_token: Your Qualtrics API token
        output_folder: Directory where files will be saved
        data_center: Your Qualtrics data center ID (default: 'yourdatacenterid')
    """

    output_folder = Path(output_folder)
    ios.ensure_dir(output_folder)

    # Get survey responses

    qconfig = QualtricsConfig(api_token=api_token, datacenter=data_center, base_url=None)
    q = Qualtrics(config=qconfig)
    responses, survey_id = helper.get_responses(q, survey_name)

    # qconfig = QualtricsConfig(api_token=api_token, datacenter=data_center, base_url=None)
    # q = Qualtrics(config=qconfig)

    # r = q._request("GET", f"{q.config.api_base}/whoami")
    # print("Test API request response:", r.json().get("meta", {}).get('httpStatus', None))

    # survey_id = q.find_survey_id_by_name(survey_name)
    # print(f"Found survey ID: {survey_id} for survey name: {survey_name}")

    # responses = q.export_responses_json(
    #     survey_id,
    #     payload_overrides={
    #         # add export options here if you use them
    #         # "useLabels": True,
    #     },
    # )

    # responses = list(responses)
    # print(f"Found {len(responses)} responses in survey {survey_name} ({survey_id})")


    # Get a lis of already downloaded files to avoid re-downloading

    reponses_to_skip = set()
    for sub in output_folder.iterdir():
        if not sub.is_dir():
            continue

        response_id = sub.name

        # check if it contains at least one file
        has_files = any(p.is_file() for p in sub.iterdir())
        if has_files:
            # do something
            reponses_to_skip.add(response_id)
            
    print(f"Skipping {len(reponses_to_skip)} responses that have already been downloaded.")
    print(f"Will download files for {len(responses) - len(reponses_to_skip)} responses.")


    # Download uploaded files 

    n = q.save_uploaded_files_by_response_id(
        survey_id=survey_id,
        responses=responses,
        reponses_to_skip=reponses_to_skip,
        export_tag=file_upload_tag,
        out_dir=output_folder,
    )

    print(f"Saved {n} uploaded files to {output_folder.resolve()}")

######################################################
# MAIN
######################################################
if __name__ == "__main__":
    
    parser = argparse.ArgumentParser(description="Download Qualtrics survey uploaded files in batch.")
    parser.add_argument("--config_fn", type=str, help="Path to config file", default='../../config.conf')
    args = parser.parse_args()

    config = configparser.ConfigParser()
    config.read(args.config_fn)
    survey_name = config['qualtrics']['survey_name']
    file_upload_tag = config['qualtrics']['file_upload_tag']

    qualtrics_config = configparser.ConfigParser()
    qualtrics_config.read(config['qualtrics']['config_path'])
    qualtrics_api_token = qualtrics_config['qualtrics']['api_token']
    qualtrics_data_center = qualtrics_config['qualtrics']['data_center']

    main(survey_name = survey_name,
         api_token = qualtrics_api_token,
         data_center = qualtrics_data_center,
         output_folder = '../data/raw/qualtrics_uploaded_files',
         file_upload_tag=file_upload_tag
    )
