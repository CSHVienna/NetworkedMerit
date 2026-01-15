from libs.qualtrics.client import QualtricsConfig
from libs.qualtrics.client import Qualtrics

def get_responses(qualtrics: Qualtrics, survey_name: str):

    r = qualtrics._request("GET", f"{qualtrics.config.api_base}/whoami")
    print("Test API request response:", r.json().get("meta", {}).get('httpStatus', None))

    survey_id = qualtrics.find_survey_id_by_name(survey_name)
    print(f"Found survey ID: {survey_id} for survey name: {survey_name}")

    responses = qualtrics.export_responses_json(
        survey_id,
        payload_overrides={
            # add export options here if you use them
            # "useLabels": True,
        },
    )

    responses = list(responses)
    print(f"Found {len(responses)} responses in survey {survey_name} ({survey_id})")
    return responses, survey_id