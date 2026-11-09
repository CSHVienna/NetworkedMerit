# Data (data/)

Inputs of the project. Only this README is in git: the shareable files, including
the README of each subfolder (what goes there, how it was obtained, whether it is
shared), are on Zenodo (see "Data" in the top-level README); the survey files that
identify people are not shared.

| Folder | Contents | Shared |
|---|---|---|
| `external/country_indices/` | country-level indices from third-party sources (one subfolder per source; URLs and download dates in its README) | Zenodo, where the source's licence allows; otherwise download from the URL given |
| `raw/openalex/` | OpenAlex institutions snapshot | Zenodo |
| `raw/rankings/` | QS World University Rankings 2024 | see its README |
| `survey/labels/` | question and answer texts of the survey | Zenodo |
| `survey/responses/`, `survey/qualtrics_uploaded_files/`, `survey/respondents_metadata/`, `survey/target/` | survey responses and respondent / invited-author metadata | no (privacy) |
| `cache/` | API caches (e.g. OpenAlex searches), rebuilt on demand | no |
| `temp/` | scratch files, may be removed at any time | no |

`_backups/` and `_dev/` folders hold superseded or experimental files and are never
shared.
