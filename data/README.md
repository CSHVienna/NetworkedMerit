# Data (data/)

This directory contains all data files for the project, organized by source and type.

## Structure

### raw/
**Raw, immutable public data files**
- Original data as they are downloaded or retrieved
- Files in this directory are never modified
- Should be treated as read-only
- `openalex/`: OpenAlex institution data (CSV files)
- `rankings/`: Institutional ranking data

### survey/
**Survey and questionnaire data (non-public)**
- `qualtrics_uploaded_files/`: Response files uploaded from Qualtrics surveys
  - Each subdirectory corresponds to a response ID (e.g., R_10wvZ3nLgVK3h5m)
- `respondents_metadata/`: Metadata and information about survey respondents

### temp/
**Temporary data and working files**
- Intermediate processing files
- Temporary outputs during analysis
- Files in this directory may be removed without warning

## Important Notes
- **Data files are typically not committed to git** (see .gitignore)
- Large data files should be stored externally (e.g., cloud storage, data repositories)
- See `data/raw/README.md` for instructions on how to obtain raw data
- Document data sources, licenses, and preprocessing steps in appropriate subdirectories
