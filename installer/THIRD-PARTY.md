# Third-party components

The portable build bundles Python and the following runtime libraries. Their
licenses remain in effect; this file is a notice, not a replacement for the
upstream license texts.

| Component | License | Project |
|---|---|---|
| Python | PSF License 2.0 | https://www.python.org/ |
| FastAPI | MIT | https://github.com/fastapi/fastapi |
| Starlette | BSD-3-Clause | https://github.com/encode/starlette |
| Uvicorn | BSD-3-Clause | https://github.com/encode/uvicorn |
| Jinja2 | BSD-3-Clause | https://github.com/pallets/jinja |
| Pydantic | MIT | https://github.com/pydantic/pydantic |
| pandas | BSD-3-Clause | https://github.com/pandas-dev/pandas |
| NumPy | BSD-3-Clause | https://github.com/numpy/numpy |
| Kaggle learntools | Apache-2.0 | https://github.com/Kaggle/learntools |
| psutil | BSD-3-Clause | https://github.com/giampaolo/psutil |
| py-mini-racer | ISC | https://github.com/sqreen/PyMiniRacer |
| V8 | BSD-3-Clause | https://v8.dev/ |
| CodeMirror 5 | MIT | https://github.com/codemirror/codemirror5 |

The bundled CodeMirror license text is in `LICENSES/CodeMirror.txt`. The
vendored `learntools` subset and its Apache-2.0 license are in
`app/content/kaggle_learn/`.

CodeWars and Kaggle are trademarks of their respective owners. The CodeWars
tasks and the adapted tasks for 15 Kaggle Learn courses are original offline
exercises. The Python and Intro to Programming tasks are based on the
Apache-2.0 Kaggle Learn exercise notebooks and are checked with the vendored
`learntools` package.
