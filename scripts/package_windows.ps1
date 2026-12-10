# Package the Windows executable, portable zip and per-user installer zip.
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

$Exe = Join-Path $Root "release\abramyan-exam-windows-x86_64.exe"
if (-not (Test-Path $Exe)) {
    throw "Build the executable first: scripts\build_windows.ps1"
}
$Hash = (Get-FileHash $Exe -Algorithm SHA256).Hash.ToLower()
"$Hash  abramyan-exam-windows-x86_64.exe" | Set-Content release\SHA256SUMS-windows -Encoding ascii

$Readme = Join-Path $Root "README.md"
$ThirdParty = Join-Path $Root "installer\THIRD-PARTY.md"
$CodeMirrorLicense = Join-Path $Root "app\static\vendor\codemirror\LICENSE"
$MiniRacerLicense = Join-Path $Root "installer\LICENSES\PyMiniRacer.txt"
$V8License = Join-Path $Root "installer\LICENSES\V8.txt"

$Portable = Join-Path $Root "release\abramyan-exam-windows-x86_64.zip"
$Stage = Join-Path $env:TEMP ("abramyan-portable-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force $Stage, "$Stage\LICENSES" | Out-Null
Copy-Item $Exe "$Stage\abramyan-exam-windows-x86_64.exe"
Copy-Item $Readme "$Stage\README.md"
Copy-Item (Join-Path $Root "release\README.md") "$Stage\README-USER.md"
Copy-Item $ThirdParty "$Stage\LICENSES\THIRD-PARTY.md"
Copy-Item $CodeMirrorLicense "$Stage\LICENSES\CodeMirror.txt"
Copy-Item $MiniRacerLicense "$Stage\LICENSES\PyMiniRacer.txt"
Copy-Item $V8License "$Stage\LICENSES\V8.txt"
Copy-Item "$Root\release\SHA256SUMS-windows" "$Stage\SHA256SUMS-windows"
Compress-Archive -Path "$Stage\*" -DestinationPath $Portable -Force
Remove-Item $Stage -Recurse -Force

$Installer = Join-Path $Root "release\abramyan-exam-windows-x86_64-user-installer.zip"
$Stage = Join-Path $env:TEMP ("abramyan-installer-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force $Stage, "$Stage\LICENSES" | Out-Null
Copy-Item $Exe "$Stage\abramyan-exam-windows-x86_64.exe"
Copy-Item "$Root\installer\windows\install.ps1" "$Stage\install.ps1"
Copy-Item "$Root\installer\windows\install.cmd" "$Stage\install.cmd"
Copy-Item "$Root\installer\windows\uninstall.ps1" "$Stage\uninstall.ps1"
Copy-Item $Readme "$Stage\README.md"
Copy-Item (Join-Path $Root "release\README.md") "$Stage\README-USER.md"
Copy-Item $ThirdParty "$Stage\LICENSES\THIRD-PARTY.md"
Copy-Item $CodeMirrorLicense "$Stage\LICENSES\CodeMirror.txt"
Copy-Item $MiniRacerLicense "$Stage\LICENSES\PyMiniRacer.txt"
Copy-Item $V8License "$Stage\LICENSES\V8.txt"
Copy-Item "$Root\release\SHA256SUMS-windows" "$Stage\SHA256SUMS-windows"
@"
Установка без прав администратора
================================
1. Распакуйте архив в любую папку.
2. Запустите install.cmd (или install.ps1 через PowerShell).
3. Приложение установится в %LOCALAPPDATA%\Programs\AbramyanExam,
   ярлыки появятся в меню Пуск и на рабочем столе.
4. Удаление: uninstall.ps1 в папке установки или Параметры -> Приложения.
"@ | Set-Content "$Stage\INSTALL.txt" -Encoding utf8
Compress-Archive -Path "$Stage\*" -DestinationPath $Installer -Force
Remove-Item $Stage -Recurse -Force

$Rows = @()
foreach ($File in @($Portable, $Installer)) {
    $Hash = (Get-FileHash $File -Algorithm SHA256).Hash.ToLower()
    $Rows += "$Hash  $([IO.Path]::GetFileName($File))"
}
$Rows | Set-Content release\SHA256SUMS-windows-release -Encoding ascii

$Iscc = @(
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\Inno\ISCC.exe")
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($Iscc) {
    Write-Host "==> Building per-user setup.exe with Inno Setup"
    & $Iscc "installer\windows\abramyan-exam.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
} else {
    Write-Host "Inno Setup not found; portable and user-installer zips are ready."
}

Write-Host "==> Portable: $Portable"
Get-Item $Portable, $Installer | Select-Object Name, Length
Write-Host "==> SHA256"
Get-Content release\SHA256SUMS-windows-release
