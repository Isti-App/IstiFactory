# Installs IstiFactory as a plugin for Google Antigravity (global: ~/.gemini/config/plugins/istifactory).
# Re-run to update. Usage: scripts/install-antigravity.ps1 [-Config <dir>]   (default: ~/.gemini/config)
param([string]$Config = (Join-Path $HOME ".gemini/config"))
$ErrorActionPreference = "Stop"
$repo = Split-Path $PSScriptRoot -Parent
if (Test-Path (Join-Path $repo ".git")) { git -C $repo pull --ff-only -q 2>$null }
$dest = Join-Path $Config "plugins/istifactory"
if ((Split-Path $dest -Leaf) -ne "istifactory" -or (Split-Path (Split-Path $dest -Parent) -Leaf) -ne "plugins") { throw "refusing odd destination: $dest" }
if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item (Join-Path $repo "skills"), (Join-Path $repo "scripts") $dest -Recurse -Force
Remove-Item (Join-Path $dest "scripts/design/node_modules"), (Join-Path $dest "scripts/__pycache__") -Recurse -Force -ErrorAction SilentlyContinue
Copy-Item (Join-Path $repo ".antigravity-plugin/plugin.json") (Join-Path $dest "plugin.json")
Copy-Item (Join-Path $repo "THIRD_PARTY_NOTICES.md") $dest
if (Test-Path (Join-Path $repo ".git")) { git -C $repo rev-parse HEAD | Set-Content (Join-Path $dest ".istifactory-version") }
Write-Host "Installed to $dest (restart Antigravity, or refresh Customizations > Plugins)"
