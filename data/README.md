# Data (data/)

This directory contains all data files for the project, organized by processing stage.

## Structure

### raw/
**Raw, immutable data files**
- Original data as downloaded or received
- Never modify files in this directory
- Should be treated as read-only

### processed/
**Cleaned and processed data ready for analysis**
- Cleaned datasets
- Merged and transformed data
- Final datasets used in analyses

### interim/
**Intermediate data transformations**
- Temporary data files during processing
- Intermediate steps between raw and processed

## Important Notes
- **Data files are typically not committed to git** (see .gitignore)
- Large data files should be stored externally (e.g., cloud storage, data repositories)
- Include a `data/raw/README.md` with instructions on how to obtain the data
- Document data sources, licenses, and preprocessing steps
