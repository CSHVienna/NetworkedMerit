# Libraries (`code/libs/`)

All the logic behind the scripts and notebooks. Scripts parse arguments and call
these functions; notebooks call them and display the results. Data handling and
figures are kept apart (`visuals/` only draws).

| Package | What it holds |
|---|---|
| `utils/` | `paths.py` (default location of every input and output), `constants.py` (signal groups, IDs, colors, cultural dimensions, category maps shared by all figures and tables), `stats.py`, `ios.py` (saving figures, folders), `cli.py` (argument helpers), `runlog.py` |
| `effects/` | Model estimates: Figure 2/3 loaders, contrast signs and line IDs, BH correction, SI LaTeX tables |
| `survey/` | `questions.py` (question registry), `descriptives.py` (aggregated SI frequencies), `demographics.py` (reported vs inferred, name match), `validation.py`, `annotation.py` |
| `country/` | Country indices: loading and name normalization, clustering, redundancy, cultural values, `pipeline.py` |
| `visuals/` | Figures: `ame_forest_plot.py` (Fig. 2), `predprob_culture.py` (Fig. 3), `survey.py`, `validation.py`, `multiple_testing.py`, `maps.py`, `country.py`, `matrix.py`, `style.py` + `paper.mplstyle` (shared look: fonts, printed sizes, PDF font embedding) |
| `html/` | HTML report of the country clusters |
| `qualtrics/`, `openalex/` | API clients and the respondents' network features |

Import as `from libs.<package> import …` with `code/` on the path (scripts and
notebooks add it themselves).
