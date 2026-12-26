#!/usr/bin/env bash
# Copies the skill into a skills directory used by Codex (and other SKILL.md-aware tools).
# Usage: scripts/install-skill.sh [target_dir]   (default: ~/.agents/skills; older Codex: ~/.codex/skills)
set -euo pipefail
[ -d "$(dirname "$0")/../.git" ] && git -C "$(dirname "$0")/.." pull --ff-only -q 2>/dev/null || true
src="$(cd "$(dirname "$0")/.." && pwd)/skills/istifactory"
dest="${1:-$HOME/.agents/skills}/istifactory"
mkdir -p "$dest"
cp -r "$src"/. "$dest"/
echo "Installed to $dest"
