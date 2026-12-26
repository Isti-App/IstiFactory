# Usage: scripts/install-skill.ps1 [-Target <dir>]   (default: ~/.agents/skills; older Codex: ~/.codex/skills)
param([string]$Target = (Join-Path $HOME ".agents/skills"))
$src = Join-Path (Split-Path $PSScriptRoot -Parent) "skills/istifactory"
$dest = Join-Path $Target "istifactory"
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item (Join-Path $src "*") $dest -Recurse -Force
Write-Host "Installed to $dest"
