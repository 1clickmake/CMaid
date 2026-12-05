$ErrorActionPreference = "Stop"
Write-Host ""
Write-Host "  === CMaid Desktop AI Assistant Installer ===" -ForegroundColor Cyan

$InstallDir = Join-Path $env:LOCALAPPDATA "CMaid"
$ZipUrl = "https://github.com/1clickmake/CMaid/archive/refs/heads/main.zip"
$TmpZip = Join-Path $env:TEMP "cmaid_main.zip"
$TmpExt = Join-Path $env:TEMP "cmaid_extract"

Write-Host "[1/4] Downloading CMaid from GitHub..." -ForegroundColor Yellow
Invoke-WebRequest -Uri $ZipUrl -OutFile $TmpZip -UseBasicParsing
if (Test-Path $TmpExt) { Remove-Item $TmpExt -Recurse -Force }
Expand-Archive -Path $TmpZip -DestinationPath $TmpExt -Force

$ExtractedRoot = Join-Path $TmpExt "CMaid-main"
if (-not (Test-Path $InstallDir)) { New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null }

# Preserve user's existing config.json & memory if upgrading
Get-ChildItem -Path $ExtractedRoot -Force | ForEach-Object {
    if ($_.Name -eq "config.json" -and (Test-Path (Join-Path $InstallDir "config.json"))) { return }
    Copy-Item -Path $_.FullName -Destination $InstallDir -Recurse -Force
}

Remove-Item $TmpZip -Force -ErrorAction SilentlyContinue
Remove-Item $TmpExt -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "[2/4] Preparing isolated Python environment (uv)..." -ForegroundColor Yellow
$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uvCmd) {
    $uvLocal = Join-Path $env:USERPROFILE ".local\bin\uv.exe"
    if (-not (Test-Path $uvLocal)) {
        irm https://astral.sh/uv/install.ps1 | iex
    }
    $env:Path = "$(Join-Path $env:USERPROFILE '.local\bin');$env:Path"
}

Set-Location $InstallDir
if (-not (Test-Path ".venv")) {
    uv venv .venv --python 3.11
}

Write-Host "[3/4] Installing dependencies (PySide6, edge-tts, Pillow)..." -ForegroundColor Yellow
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt

Write-Host "[4/4] Creating Desktop shortcut & launching CMaid..." -ForegroundColor Yellow
$WshShell = New-Object -ComObject WScript.Shell
$DesktopDir = [Environment]::GetFolderPath("Desktop")
$Shortcut = $WshShell.CreateShortcut((Join-Path $DesktopDir "CMaid.lnk"))
$Shortcut.TargetPath = "wscript.exe"
$Shortcut.Arguments = "`"$(Join-Path $InstallDir 'Start_CMaid.vbs')`""
$Shortcut.WorkingDirectory = $InstallDir
$Shortcut.Save()

Start-Process "wscript.exe" -ArgumentList "`"$(Join-Path $InstallDir 'Start_CMaid.vbs')`""
Write-Host ""
Write-Host "  CMaid installation complete! Look at the bottom-right corner." -ForegroundColor Green
