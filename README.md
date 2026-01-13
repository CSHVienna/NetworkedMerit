# PerceptionNetworkFairness
Perception of Network Fairness in Academic Hiring

## Project Structure

This project follows a modular structure to keep code, data, and results organized and separate:

```
PerceptionNetworkFairness/
├── src/                    # Source code (library modules)
│   └── README.md          # Documentation for source code organization
├── notebooks/             # Jupyter notebooks for analysis
│   └── README.md          # Documentation for notebooks
├── scripts/               # Standalone scripts for automation
│   └── README.md          # Documentation for scripts
├── data/                  # Data files (not tracked in git)
│   ├── raw/              # Raw, immutable data
│   ├── processed/        # Cleaned and processed data
│   ├── interim/          # Intermediate data transformations
│   └── README.md         # Documentation for data organization
├── results/               # Analysis outputs (selectively tracked in git)
│   ├── figures/          # Generated plots and visualizations
│   ├── tables/           # Generated tables and statistics
│   ├── models/           # Saved models
│   └── README.md         # Documentation for results
├── tests/                 # Unit and integration tests
│   └── README.md         # Documentation for testing
├── docs/                  # Project documentation
│   └── README.md         # Documentation guidelines
├── .gitignore            # Git ignore rules
└── README.md             # This file
```

## Getting Started

Each directory contains a README.md file with specific guidelines and best practices. Please review them before contributing.

### Directory Purposes

- **src/**: Reusable Python modules and packages
- **notebooks/**: Jupyter notebooks for exploratory analysis and visualization
- **scripts/**: Standalone scripts for data processing and automation
- **data/**: All data files, organized by processing stage (raw/interim/processed)
- **results/**: Analysis outputs including figures, tables, and models
- **tests/**: Unit and integration tests for code quality
- **docs/**: Project documentation and guides
