param(
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA "Programs\AbramyanExam")
)
$ErrorActionPreference = "Stop"

$Source = Join-Path $PSScriptRoot "abramyan-exam-windows-x86_64.exe"
if (-not (Test-Path $Source)) {
    throw "Не найден abramyan-exam-windows-x86_64.exe рядом с installer."
}

New-Item -ItemType Directory -Force $InstallDir | Out-Null
$Target = Join-Path $InstallDir "abramyan-exam.exe"
Copy-Item $Source $Target -Force
Copy-Item (Join-Path $PSScriptRoot "uninstall.ps1") (Join-Path $InstallDir "uninstall.ps1") -Force

$Shell = New-Object -ComObject WScript.Shell
$StartMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
$Desktop = [Environment]::GetFolderPath("Desktop")
New-Item -ItemType Directory -Force $StartMenu | Out-Null

foreach ($LnkPath in @(
    (Join-Path $StartMenu "Abramyan Exam.lnk"),
    (Join-Path $Desktop "Abramyan Exam.lnk")
)) {
    $Shortcut = $Shell.CreateShortcut($LnkPath)
    $Shortcut.TargetPath = $Target
    $Shortcut.WorkingDirectory = $InstallDir
    $Shortcut.Description = "Экзамен: Абрамян, CodeWars, Kaggle"
    $Shortcut.Save()
}

$UninstallKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\AbramyanExam"
New-Item -Path $UninstallKey -Force | Out-Null
Set-ItemProperty $UninstallKey -Name "DisplayName" -Value "Abramyan Exam"
Set-ItemProperty $UninstallKey -Name "DisplayVersion" -Value "1.6.0"
Set-ItemProperty $UninstallKey -Name "Publisher" -Value "abramyanExam"
Set-ItemProperty $UninstallKey -Name "InstallLocation" -Value $InstallDir
Set-ItemProperty $UninstallKey -Name "DisplayIcon" -Value $Target
Set-ItemProperty $UninstallKey -Name "UninstallString" -Value "powershell -NoProfile -ExecutionPolicy Bypass -File `"$InstallDir\uninstall.ps1`""
Set-ItemProperty $UninstallKey -Name "NoModify" -Value 1 -Type DWord
Set-ItemProperty $UninstallKey -Name "NoRepair" -Value 1 -Type DWord

Write-Host "Установлено: $Target"
Write-Host "Ярлыки: меню Пуск и рабочий стол."
Write-Host "Удаление: $InstallDir\uninstall.ps1 или Параметры → Приложения."
