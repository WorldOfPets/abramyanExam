param(
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA "Programs\AbramyanExam")
)
$ErrorActionPreference = "Stop"

$StartMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
$Desktop = [Environment]::GetFolderPath("Desktop")
foreach ($LnkPath in @(
    (Join-Path $StartMenu "Abramyan Exam.lnk"),
    (Join-Path $Desktop "Abramyan Exam.lnk")
)) {
    Remove-Item $LnkPath -Force -ErrorAction SilentlyContinue
}
Remove-Item "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\AbramyanExam" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item $InstallDir -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "Приложение и его данные удалены."
