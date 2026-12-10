#!/usr/bin/env bash
# Build portable Linux artifacts with PyInstaller.
# Run from the repository root or with `bash scripts/build_linux.sh` inside WSL.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# Keep the Linux environment outside the project when the checkout is on a
# Windows drive mounted into WSL (uv cannot reliably replace a Windows venv).
export UV_PROJECT_ENVIRONMENT="${UV_PROJECT_ENVIRONMENT:-$HOME/.cache/abramyan-exam-venv}"

echo "==> Syncing Python environment ($UV_PROJECT_ENVIRONMENT)"
uv sync --extra dev

echo "==> Building sandbox runner (onedir, includes pandas/numpy)"
rm -rf build/runner-dist build/runner-work build/spec
MINI_RACER="$(uv run python -c "import pathlib, py_mini_racer; p = pathlib.Path(py_mini_racer.__file__).parent; print(next(p.glob('libmini_racer*')))")"
ICU_DATA="$(uv run python -c "import pathlib, py_mini_racer; p = pathlib.Path(py_mini_racer.__file__).parent; print(p / 'icudtl.dat')")"
if [[ ! -f "$MINI_RACER" ]]; then
  echo "mini_racer shared library not found" >&2
  exit 1
fi
if [[ ! -f "$ICU_DATA" ]]; then
  echo "icudtl.dat not found" >&2
  exit 1
fi
uv run pyinstaller \
  --clean --noconfirm --onedir \
  --name exam-runner \
  --paths . \
  --copy-metadata pandas \
  --copy-metadata numpy \
  --hidden-import pandas \
  --hidden-import numpy \
  --collect-data pandas \
  --hidden-import py_mini_racer \
  --add-binary "$MINI_RACER:py_mini_racer" \
  --add-binary "$ICU_DATA:py_mini_racer" \
  --add-data "$ROOT/app/content/kaggle_learn/learntools:learntools" \
  --add-data "$ROOT/app/content/kaggle_learn/IPython:IPython" \
  --distpath build/runner-dist \
  --workpath build/runner-work \
  --specpath build/spec \
  app/sandbox_runner.py

echo "==> Building exam desktop application"
rm -rf build/app-work build/app-spec dist
uv run pyinstaller \
  --clean --noconfirm --onefile \
  --name abramyan-exam \
  --paths . \
  --collect-submodules uvicorn \
  --collect-submodules anyio \
  --collect-submodules Xlib \
  --hidden-import app.desktop_shell.guard.x11 \
  --hidden-import python_multipart \
  --exclude-module pandas \
  --exclude-module numpy \
  --add-data "$ROOT/app/templates:app/templates" \
  --add-data "$ROOT/app/static:app/static" \
  --add-data "$ROOT/app/content/exams.json:app/content" \
  --add-data "$ROOT/app/content/tasks.json:app/content" \
  --add-data "$ROOT/app/content/tasks_codewars.json:app/content" \
  --add-data "$ROOT/app/content/tasks_kaggle_learn.json:app/content" \
  --add-data "$ROOT/app/content/kaggle_learn/assets:app/content/kaggle_learn/assets" \
  --add-data "$ROOT/build/runner-dist/exam-runner:exam-runner" \
  --distpath dist \
  --workpath build/app-work \
  --specpath build/app-spec \
  app/__main__.py

chmod +x dist/abramyan-exam
mkdir -p release
cp dist/abramyan-exam release/abramyan-exam-linux-x86_64
chmod +x release/abramyan-exam-linux-x86_64
(cd release && sha256sum abramyan-exam-linux-x86_64 > SHA256SUMS)
echo
echo "==> Built: $ROOT/release/abramyan-exam-linux-x86_64"
ls -lh release/abramyan-exam-linux-x86_64
echo "==> SHA256"
cat release/SHA256SUMS
