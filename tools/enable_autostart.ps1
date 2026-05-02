# Re-creates only the Startup shortcut (Start Menu shortcut left as-is).

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonw     = Join-Path $projectRoot '.venv\Scripts\pythonw.exe'
$mainScript  = Join-Path $projectRoot 'src\main.py'
$icon        = Join-Path $projectRoot 'assets\nekoicon.ico'

if (-not (Test-Path $pythonw)) {
    Write-Host "[error] venv not found. Run run.bat at least once first." -ForegroundColor Red
    exit 1
}

$startup = [Environment]::GetFolderPath('Startup')
$path    = Join-Path $startup 'Cat Gatekeeper.lnk'

$shell = New-Object -ComObject WScript.Shell
$sc = $shell.CreateShortcut($path)
$sc.TargetPath       = $pythonw
$sc.Arguments        = '-X utf8 "' + $mainScript + '"'
$sc.WorkingDirectory = $projectRoot
$sc.IconLocation     = $icon
$sc.WindowStyle      = 7
$sc.Description      = 'Cat Gatekeeper - Pomodoro guard with cute orange cat'
$sc.Save()

Write-Host "[ok] auto-start enabled. Will run on next Windows login."
