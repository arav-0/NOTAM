$ErrorActionPreference = "Stop"
$StartupDir = [Environment]::GetFolderPath("Startup")
$TargetVbs = Join-Path $PSScriptRoot "..\backend\start_hidden.vbs" | Resolve-Path
$PythonExe = (Get-Command pythonw -ErrorAction SilentlyContinue).Source
if (-not $PythonExe) {
    $PythonExe = (Get-Command python).Source
}
$BackendDir = (Join-Path $PSScriptRoot "..\backend" | Resolve-Path).Path

$LauncherPath = Join-Path $StartupDir "NOTAMIntelligenceDashboard.vbs"
$Content = @"
Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "$BackendDir"
WshShell.Environment("Process")("NO_BROWSER") = "1"
WshShell.Run """$PythonExe"" ""$BackendDir\run_local.py""", 0, False
"@

Set-Content -Path $LauncherPath -Value $Content -Encoding ASCII
Write-Host "Installed Windows Startup launcher at: $LauncherPath"
Write-Host "NOTAM Intelligence will now start automatically on every Windows login at http://127.0.0.1:8000"
