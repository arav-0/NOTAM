$StartupDir = [Environment]::GetFolderPath("Startup")
$LauncherPath = Join-Path $StartupDir "NOTAMIntelligenceDashboard.vbs"
if (Test-Path $LauncherPath) {
    Remove-Item $LauncherPath -Force
    Write-Host "Removed Windows Startup launcher: $LauncherPath"
} else {
    Write-Host "No startup launcher found at: $LauncherPath"
}
