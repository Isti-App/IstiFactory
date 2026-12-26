#!/usr/bin/env bash
# Installs IstiFactory as a plugin for Google Antigravity (global: ~/.gemini/config/plugins/istifactory).
# Antigravity has no hook for Claude's self-update, so re-run this script to update.
# Usage: scripts/install-antigravity.sh [config_dir]   (default: ~/.gemini/config; env GEMINI_CONFIG also works)
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
[ -d "$repo/.git" ] && git -C "$repo" pull --ff-only -q 2>/dev/null || true
config="${1:-${GEMINI_CONFIG:-$HOME/.gemini/config}}"
dest="$config/plugins/istifactory"
case "$dest" in */plugins/istifactory) ;; *) echo "refusing odd destination: $dest" >&2; exit 1;; esac
rm -rf "$dest"; mkdir -p "$dest"
cp -r "$repo/skills" "$repo/scripts" "$dest"/
rm -rf "$dest/scripts/design/node_modules" "$dest/scripts/__pycache__"
cp "$repo/.antigravity-plugin/plugin.json" "$dest/plugin.json"
cp "$repo/THIRD_PARTY_NOTICES.md" "$dest"/
if [ -d "$repo/.git" ]; then git -C "$repo" rev-parse HEAD > "$dest/.istifactory-version"
else gh api repos/Isti-App/IstiFactory/commits/main -q .sha > "$dest/.istifactory-version" 2>/dev/null || true; fi
echo "Installed to $dest (restart Antigravity, or refresh Customizations > Plugins)"
