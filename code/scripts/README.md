# Scripts (scripts/)

This directory contains standalone scripts for data processing, automation, and running analyses.

## Purpose
Use scripts for:
- Data downloading and preprocessing
- Running batch analyses
- Automated workflows
- Command-line tools

## Best Practices
- Make scripts executable and well-documented
- Use argparse or click for command-line arguments
- Import reusable code from `src/` directory
- Save outputs to appropriate `data/` or `results/` directories
- When inside `scripts`, run `export PYTHONPATH="${PYTHONPATH}:../"` 

## Example
```bash
python scripts/download_data.py --output data/raw/
python scripts/preprocess_data.py --input data/raw/ --output data/processed/
python scripts/run_analysis.py --config config.yaml
```
