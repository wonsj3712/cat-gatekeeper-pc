# Removes both Start Menu and Startup shortcuts.

$ErrorActionPreference = 'Continue'
$linkName  = 'Cat Gatekeeper.lnk'
$startMenu = [Environment]::GetFolderPath('Programs')
$startup   = [Environment]::GetFolderPath('Startup')

foreach ($path in @((Join-Path $startMenu $linkName), (Join-Path $startup $linkName))) {
    if (Test-Path $path) {
        Remove-Item -LiteralPath $path -Force
        Write-Host "[removed] $path"
    } else {
        Write-Host "[skip]    $path  (not present)"
    }
}
