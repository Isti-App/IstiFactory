#!/usr/bin/env bash
# Pulls the IstiFactory clone and updates every tool that is present on this machine:
#   Codex + opencode (~/.agents/skills), Copilot (~/.copilot/skills), Antigravity (~/.gemini/config/plugins),
#   Claude Code (marketplace + plugin update, applies after restart).
# Usage: scripts/update-all.sh
set -uo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
[ -d "$repo/.git" ] && git -C "$repo" pull --ff-only -q 2>/dev/null || echo "note: could not fast-forward the clone (offline, or local changes); using it as is"
done_list=(); skipped=()
run() { local name="$1"; shift; if "$@" >/dev/null; then done_list+=("$name"); else skipped+=("$name (failed)"); fi; }

if [ -d "$HOME/.agents" ] || [ -d "$HOME/.codex" ] || [ -d "$HOME/.config/opencode" ]; then
  run "Codex/opencode ~/.agents/skills" bash "$repo/scripts/install-skill.sh" "$HOME/.agents/skills"
else skipped+=("Codex/opencode (not found)"); fi
if [ -d "$HOME/.copilot" ]; then
  run "Copilot ~/.copilot/skills" bash "$repo/scripts/install-skill.sh" "$HOME/.copilot/skills"
else skipped+=("Copilot (not found)"); fi
if [ -d "$HOME/.gemini/config" ]; then
  run "Antigravity ~/.gemini/config/plugins" bash "$repo/scripts/install-antigravity.sh"
else skipped+=("Antigravity (not found)"); fi
if command -v claude >/dev/null 2>&1 && claude plugin list 2>/dev/null | grep -q 'istifactory@istifactory'; then
  run "Claude Code (restart or /reload-plugins to apply)" bash -c 'claude plugin marketplace update istifactory && claude plugin update istifactory@istifactory'
else skipped+=("Claude Code (plugin not installed)"); fi

echo "IstiFactory $(git -C "$repo" rev-parse --short HEAD 2>/dev/null)"
for x in "${done_list[@]:-}"; do [ -n "$x" ] && echo "  updated: $x"; done
for x in "${skipped[@]:-}"; do [ -n "$x" ] && echo "  skipped: $x"; done
echo "Restart the tools to load the new version."
