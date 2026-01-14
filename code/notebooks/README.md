# Notebooks (notebooks/)

This directory contains Jupyter notebooks for exploratory data analysis, visualization, and experimentation.

## Directory Structure

- **dev/**: Development and experimental notebooks
  - For quick and dirty code, prototyping, and ad-hoc analysis
  - Filename convention: `_<filename>.ipynb` (e.g., `_test_idea.ipynb`, `_explore_data.ipynb`)
  - The underscore prefix indicates these are work-in-progress/temporary notebooks

## Purpose
Use notebooks for:
- Exploratory data analysis (EDA)
- Prototyping and experimentation
- Generating visualizations and reports
- Interactive analysis and documentation

## Naming Convention
Use descriptive names with numbers for ordering:
- `01_data_exploration.ipynb`
- `02_network_analysis.ipynb`
- `03_fairness_metrics.ipynb`

For development notebooks in `dev/`:
- `_<descriptive_name>.ipynb`
- Example: `_test_qualtrics_api.ipynb`, `_explore_rankings.ipynb`

## Best Practices
- Keep notebooks focused on specific analyses
- Import reusable code from `libs/` directory
- Save final outputs to `results/` directory
- Document your findings and methodology
- Use the `dev/` folder for experimental work that isn't ready for production
