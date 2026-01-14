# PerceptionNetworkFairness
Perception of Network Fairness in Academic Hiring

## Project Structure

This project follows a modular structure to keep code, data, and results organized and separate:

```
PerceptionNetworkFairness/
├── code/                 # All source code
│   ├── libs/             # Source code (library modules)
│   │   ├── qualtrics/    # Qualtrics API client
│   │   ├── utils/        # Utility modules
│   │   └── README.md     # Documentation for source code organization
│   ├── notebooks/        # Jupyter notebooks for analysis
│   │   ├── dev/          # Development notebooks (_<filename>.ipynb for quick and dirty code)
│   │   └── README.md     # Documentation for notebooks
│   └── scripts/          # Standalone scripts for automation
│       └── README.md     # Documentation for scripts
├── data/                              # Data files 
│   ├── raw/                           # Raw, immutable data (public)
│   │   ├── openalex/                  # OpenAlex data
│   │   └── rankings/                  # Univeristy ranking data
│   ├── survey/                        # Survey-related data (non-public)
│   │   ├── qualtrics_uploaded_files/  # Files uploaded by respondents
│   │   └── respondents_metadata/      # Respondent metadata
│   ├── temp/                          # Temporary data files
│   └── README.md                      # Documentation for data organization
├── results/             # Analysis outputs (selectively tracked in git)
│   ├── figures/         # Generated plots and visualizations
│   ├── tables/          # Generated tables and statistics
│   ├── models/          # Saved models
│   └── README.md        # Documentation for results
├── tests/               # Unit and integration tests
│   └── README.md        # Documentation for testing
├── docs/                # Project documentation
│   └── README.md        # Documentation guidelines
├── config.conf          # Configuration file
├── .gitignore           # Git ignore rules
└── README.md            # This file
```

## Getting Started

**Requirements:**
- Python 3.14 or higher

Each directory contains a README.md file with specific guidelines and best practices. Please review them before contributing.

**Installation:**
```bash
pip install -r requirements.txt
```

### Configuration

The project requires a `config.conf` file in the root directory with the following structure:

```ini
# Project Configuration

[qualtrics]
config_path = /path/to/qualtrics/config/file/with/apikey/and/datacenter
survey_name = <name_of_the_survey>
file_upload_tag = QID<QUESTION_ID>_FILE_ID
```

### Directory Purposes

- **code/libs/**: Reusable Python modules and packages
- **code/notebooks/**: Jupyter notebooks for exploratory analysis and visualization
  - **code/notebooks/dev/**: Development notebooks following the `_<filename>.ipynb` convention for quick and dirty experimental code
- **code/scripts/**: Standalone scripts for data processing and automation
- **data/**: All data files, organized by type and processing stage
  - **data/raw/**: Raw, immutable data from external sources (OpenAlex, rankings)
  - **data/survey/**: Survey data including uploaded files and respondent metadata
  - **data/temp/**: Temporary data files
- **results/**: Analysis outputs including figures, tables, and models
- **tests/**: Unit and integration tests for code quality
- **docs/**: Project documentation and guides
