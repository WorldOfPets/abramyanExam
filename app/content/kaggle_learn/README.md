# Kaggle Learn task sources

This directory contains a vendored subset of the checking code from
[`Kaggle/learntools`](https://github.com/Kaggle/learntools):

- Source commit: `e9ba66dc899d3e17b80d3a1b9a5d29f430d310cb`
- License: Apache License 2.0 (see `learntools/LICENSE`)
- Vendored packages: `learntools.core`, `learntools.python`,
  `learntools.intro_to_programming`.

The exercise statements, starter code and hidden checks are derived from the
Kaggle Learn exercise notebooks. Course and lesson names remain the property of
their authors; the Apache-2.0 notice is preserved.

The small `IPython.display` shim exists because `learntools` imports
`IPython.display.display` at module import time. It does not implement the full
IPython runtime.

Exact task JSON is written to `app/content/tasks_kaggle_learn_exact.json` by
`scripts/import_kaggle_learn.py`; the final merged pack is
`app/content/tasks_kaggle_learn.json` built by `scripts/build_kaggle_learn_pack.py`.
Russian translations of the exact exercise statements live in
`app/content/kaggle_learn_translations.json` and are applied by the importer.
