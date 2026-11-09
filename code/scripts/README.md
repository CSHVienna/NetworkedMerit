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

## Examples

### Downloading Qualtrics uploaded files
```bash
python batch_qualtrics_downloader.py
```

### Generating academic networks using OpenAlex data
```bash
python batch_openalex_data_extraction.py --config_fn ../../config.conf \
--respondents_fn ../../data/survey/respondents_metadata/respondent_orcid_scholar_data.csv \
--cache_dir ../../data/cache/openalex-search-by-name \
--output_dir ../../data/survey/respondents_metadata/openalex_anonymized_networks/
```

### Paper figures
See "Reproducing the paper figures" in the top-level `README.md` for the full
pipeline: `plot_AME_overall.py`, `plot_AME_culture.py`, `plot_cultural_values.py`
and `plot_survey_descriptives.py`, plus `build_survey_country_codes.py` (Qualtrics
country answers → ISO codes) and `batch_compare_reported_vs_inferred_demographics.py`
(self-reported vs inferred gender/country/ethnicity), with `annotate_name_matches.py`
to check its survey ↔ email-metadata name matches by hand. Superseded scripts live in `_backups/`.
