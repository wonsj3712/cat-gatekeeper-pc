# Cat Gatekeeper PC - one-time setup.
# 1) Creates the Python venv and installs dependencies.
# 2) Downloads the cat assets directly from the original repo
#    (zokuzoku/cat-gatekeeper). Assets are NOT redistributed by this
#    repo because their license is "All Rights Reserved".
# 3) Converts the icon PNG into a multi-size ICO for the shortcuts.
#
# Run from the project root:    powershell -ExecutionPolicy Bypass -File .\setup.ps1
# Or just double-click setup.bat.

$ErrorActionPreference = 'Stop'

$projectRoot = $PSScriptRoot
Set-Location $projectRoot

# ---------- 1) venv ----------
$venvPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPython)) {
    Write-Host "[setup] creating virtualenv..."
    python -m venv .venv
}
& $venvPython -m pip install --upgrade pip *> $null
Write-Host "[setup] installing requirements..."
& $venvPython -m pip install -r requirements.txt *> $null
Write-Host "[ok] venv ready."

# ---------- 2) assets ----------
$assetsDir = Join-Path $projectRoot 'assets'
if (-not (Test-Path $assetsDir)) { New-Item -ItemType Directory -Path $assetsDir | Out-Null }

$base = 'https://github.com/zokuzoku/cat-gatekeeper/raw/main/assets'
$files = @{
    'neko1.webm'      = "$base/neko1.webm"
    'neko2.webm'      = "$base/neko2.webm"
    'nekoicon128.png' = "$base/nekoicon128.png"
}

foreach ($name in $files.Keys) {
    $dest = Join-Path $assetsDir $name
    if (Test-Path $dest) {
        Write-Host "[skip] $name already present."
        continue
    }
    Write-Host "[get]  $name from zokuzoku/cat-gatekeeper..."
    Invoke-WebRequest -Uri $files[$name] -OutFile $dest -UseBasicParsing
}
Write-Host "[ok] assets downloaded from upstream (not bundled in this repo)."

# ---------- 3) icon ----------
$icoPath = Join-Path $assetsDir 'nekoicon.ico'
if (-not (Test-Path $icoPath)) {
    Write-Host "[setup] generating multi-size ICO from nekoicon128.png..."
    & $venvPython -m pip install --quiet Pillow *> $null
    $py = @"
from PIL import Image
from pathlib import Path
src = Path(r'$($assetsDir)') / 'nekoicon128.png'
dst = Path(r'$($assetsDir)') / 'nekoicon.ico'
img = Image.open(src).convert('RGBA')
img.save(dst, format='ICO', sizes=[(256,256),(128,128),(64,64),(48,48),(32,32),(16,16)])
"@
    & $venvPython -c $py
    & $venvPython -m pip uninstall -y --quiet Pillow *> $null
    Write-Host "[ok] nekoicon.ico generated."
} else {
    Write-Host "[skip] nekoicon.ico already exists."
}

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "Next steps:"
Write-Host "  - Run the app:        .\run.bat"
Write-Host "  - Install shortcuts:  .\tools\install_shortcuts.bat"
