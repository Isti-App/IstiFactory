# Pulls the IstiFactory clone and updates every tool present on this machine (Codex/opencode, Copilot, Antigravity, Claude Code).
$ErrorActionPreference = "Continue"
$repo = Split-Path $PSScriptRoot -Parent
if (Test-Path (Join-Path $repo ".git")) { git -C $repo pull --ff-only -q 2>$null; if ($LASTEXITCODE) { Write-Host "note: could not fast-forward the clone; using it as is" } }
$updated = @(); $skipped = @()
function Invoke-Step($name, [scriptblock]$block) { try { & $block | Out-Null; $script:updated += $name } catch { $script:skipped += "$name (failed)" } }
$h = $HOME
if ((Test-Path "$h/.agents") -or (Test-Path "$h/.codex") -or (Test-Path "$h/.config/opencode")) { Invoke-Step "Codex/opencode ~/.agents/skills" { & "$repo/scripts/install-skill.ps1" -Target "$h/.agents/skills" } } else { $skipped += "Codex/opencode (not found)" }
if (Test-Path "$h/.copilot") { Invoke-Step "Copilot ~/.copilot/skills" { & "$repo/scripts/install-skill.ps1" -Target "$h/.copilot/skills" } } else { $skipped += "Copilot (not found)" }
if (Test-Path "$h/.gemini/config") { Invoke-Step "Antigravity ~/.gemini/config/plugins" { & "$repo/scripts/install-antigravity.ps1" } } else { $skipped += "Antigravity (not found)" }
if ((Get-Command claude -ErrorAction SilentlyContinue) -and ((claude plugin list 2>$null) -match 'istifactory@istifactory')) {
  Invoke-Step "Claude Code (restart or /reload-plugins to apply)" { claude plugin marketplace update istifactory; claude plugin update istifactory@istifactory }
} else { $skipped += "Claude Code (plugin not installed)" }
Write-Host "IstiFactory $(git -C $repo rev-parse --short HEAD 2>$null)"
$updated | ForEach-Object { Write-Host "  updated: $_" }
$skipped | ForEach-Object { Write-Host "  skipped: $_" }
Write-Host "Restart the tools to load the new version."
