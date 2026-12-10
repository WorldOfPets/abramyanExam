# Build portable Windows artifacts with PyInstaller.
# Run from the repository root in PowerShell:
#   powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

Write-Host "==> Syncing Python environment"
uv sync --extra dev

Write-Host "==> Building sandbox runner (onedir, includes pandas/numpy)"
Remove-Item -Recurse -Force build\runner-dist, build\runner-work, build\spec -ErrorAction SilentlyContinue
$MiniRacer = Join-Path $Root ".venv\Lib\site-packages\py_mini_racer\mini_racer.dll"
$IcuData = Join-Path $Root ".venv\Lib\site-packages\py_mini_racer\icudtl.dat"
if (-not (Test-Path $MiniRacer)) { throw "mini_racer.dll not found: $MiniRacer" }
if (-not (Test-Path $IcuData)) { throw "icudtl.dat not found: $IcuData" }
uv run pyinstaller `
  --clean --noconfirm --onedir `
  --name exam-runner `
  --paths . `
  --copy-metadata pandas `
  --copy-metadata numpy `
  --hidden-import pandas `
  --hidden-import numpy `
  --collect-data pandas `
  --hidden-import py_mini_racer `
  --add-binary "$MiniRacer;py_mini_racer" `
  --add-binary "$IcuData;py_mini_racer" `
  --add-data "$Root\app\content\kaggle_learn\learntools;learntools" `
  --add-data "$Root\app\content\kaggle_learn\IPython;IPython" `
  --distpath build\runner-dist `
  --workpath build\runner-work `
  --specpath build\spec `
  app\sandbox_runner.py
if ($LASTEXITCODE -ne 0) { throw "runner build failed" }

Write-Host "==> Building exam desktop application"
Remove-Item -Recurse -Force build\app-work, build\app-spec, dist -ErrorAction SilentlyContinue
uv run pyinstaller `
  --clean --noconfirm --onefile --windowed `
  --name abramyan-exam `
  --paths . `
  --collect-submodules uvicorn `
  --collect-submodules anyio `
  --hidden-import python_multipart `
  --hidden-import app.desktop_shell.guard.windows `
  --exclude-module pandas `
  --exclude-module numpy `
  --add-data "$Root\app\templates;app\templates" `
  --add-data "$Root\app\static;app\static" `
  --add-data "$Root\app\content\exams.json;app\content" `
  --add-data "$Root\app\content\tasks.json;app\content" `
  --add-data "$Root\app\content\tasks_codewars.json;app\content" `
  --add-data "$Root\app\content\tasks_kaggle_learn.json;app\content" `
  --add-data "$Root\app\content\kaggle_learn\assets;app\content\kaggle_learn\assets" `
  --add-data "$Root\build\runner-dist\exam-runner;exam-runner" `
  --distpath dist `
  --workpath build\app-work `
  --specpath build\app-spec `
  app\__main__.py
if ($LASTEXITCODE -ne 0) { throw "application build failed" }

New-Item -ItemType Directory -Force release | Out-Null
Copy-Item dist\abramyan-exam.exe release\abramyan-exam-windows-x86_64.exe -Force
$Hash = (Get-FileHash release\abramyan-exam-windows-x86_64.exe -Algorithm SHA256).Hash.ToLower()
"$Hash  abramyan-exam-windows-x86_64.exe" | Set-Content release\SHA256SUMS-windows -Encoding ascii
Write-Host ""
Write-Host "==> Built: $Root\release\abramyan-exam-windows-x86_64.exe"
Get-Item release\abramyan-exam-windows-x86_64.exe | Select-Object Length
Write-Host "==> SHA256"
Get-Content release\SHA256SUMS-windows
