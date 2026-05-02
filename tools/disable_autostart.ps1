# Removes only the Startup shortcut (Start Menu shortcut stays put).

$ErrorActionPreference = 'Continue'
$linkName = 'Cat Gatekeeper.lnk'
$startup  = [Environment]::GetFolderPath('Startup')
$path     = Join-Path $startup $linkName

if (Test-Path $path) {
    Remove-Item -LiteralPath $path -Force
    Write-Host "[ok] auto-start disabled."
} else {
    Write-Host "[skip] auto-start was already off."
}
