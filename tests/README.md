# Tests

```bash
pytest tests                 # unit and smoke tests on synthetic data (~30 s)
pytest tests --regression    # + end-to-end: every script on the real data (~6 min)
```

* `test_stats.py`, `test_constants_and_contrasts.py`, `test_effects.py`, `test_survey.py`:
  the library functions (`synthetic.py` builds small versions of the input tables).
* `test_visuals.py`: every figure builds; `test_scripts.py`: every script starts (`--help`)
  from any directory without writing files.
* `test_regression.py`: runs each script into a temporary folder and compares its
  output with `plots/` and `results/post/` (figures pixel by pixel with `pdftoppm`, tables
  byte by byte). It never writes to `data/`, `results/` or `plots/`. Files known to differ
  from the reference are listed in `KNOWN_DIFFERENCES`.
