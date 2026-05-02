# Cat Gatekeeper - install Start Menu and Startup shortcuts.
# Run by double-clicking install_shortcuts.bat (which calls this with the right policy).

$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonw     = Join-Path $projectRoot '.venv\Scripts\pythonw.exe'
$mainScript  = Join-Path $projectRoot 'src\main.py'
$icon        = Join-Path $projectRoot 'assets\nekoicon.ico'

if (-not (Test-Path $pythonw)) {
    Write-Host "[error] venv not found. Run run.bat at least once first." -ForegroundColor Red
    exit 1
}
if (-not (Test-Path $icon)) {
    Write-Host "[error] icon missing: $icon" -ForegroundColor Red
    exit 1
}

$startMenu = [Environment]::GetFolderPath('Programs')
$startup   = [Environment]::GetFolderPath('Startup')

$linkName  = 'Cat Gatekeeper.lnk'
$linkStart = Join-Path $startMenu $linkName
$linkBoot  = Join-Path $startup   $linkName

function New-Shortcut([string]$path) {
    $shell = New-Object -ComObject WScript.Shell
    $sc = $shell.CreateShortcut($path)
    $sc.TargetPath       = $pythonw
    $sc.Arguments        = '-X utf8 "' + $mainScript + '"'
    $sc.WorkingDirectory = $projectRoot
    $sc.IconLocation     = $icon
    $sc.WindowStyle      = 7    # minimized (no console flash; pythonw has no console anyway)
    $sc.Description      = 'Cat Gatekeeper - Pomodoro guard with cute orange cat'
    $sc.Save()
}

New-Shortcut $linkStart
Write-Host "[ok] Start Menu shortcut: $linkStart"

New-Shortcut $linkBoot
Write-Host "[ok] Startup shortcut   : $linkBoot"

Write-Host ""
Write-Host "Done. Type 'cat' in the Start Menu to find it."
Write-Host "Auto-start enabled: the app will run on next Windows login."
