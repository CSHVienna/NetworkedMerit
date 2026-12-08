"""Qualtrics access shared by the batch scripts."""

import configparser
from pathlib import Path

from libs.qualtrics.client import Qualtrics, QualtricsConfig


def qualtrics_from_config(config_fn: str | Path) -> tuple[Qualtrics, str, str | None]:
    """(client, survey name, file-upload tag) from the project config.

    ``config_fn`` (config.conf) has a [qualtrics] section with survey_name,
    file_upload_tag (optional) and config_path: the file holding api_token
    and data_center.
    """
    config = configparser.ConfigParser()
    config.read(config_fn)
    section = config["qualtrics"]
    credentials = configparser.ConfigParser()
    credentials.read(section["config_path"])
    client = Qualtrics(config=QualtricsConfig(
        api_token=credentials["qualtrics"]["api_token"],
        datacenter=credentials["qualtrics"]["data_center"], base_url=None))
    return client, section["survey_name"], section.get("file_upload_tag")


def get_responses(qualtrics: Qualtrics, survey_name: str) -> tuple[list, str]:
    """All responses of a survey (JSON export) and its id."""
    r = qualtrics._request("GET", f"{qualtrics.config.api_base}/whoami")
    print("Test API request response:", r.json().get("meta", {}).get("httpStatus", None))

    survey_id = qualtrics.find_survey_id_by_name(survey_name)
    print(f"Found survey ID: {survey_id} for survey name: {survey_name}")

    responses = list(qualtrics.export_responses_json(survey_id, payload_overrides={}))
    print(f"Found {len(responses)} responses in survey {survey_name} ({survey_id})")
    return responses, survey_id
