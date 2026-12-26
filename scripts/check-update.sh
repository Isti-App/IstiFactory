#!/usr/bin/env bash
# Compares the installed version with the remote main HEAD. Claude Code plugin: the cache dir name is the commit SHA
# prefix. Copy installs (Antigravity): the commit SHA is in .istifactory-version, written by the install script.
# Prints one status line for the model to act on. Never fails.
repo="Isti-App/IstiFactory"
root="$(cd "$(dirname "$0")/.." && pwd)"
[ -e "$root/.git" ] && { echo "STATUS: DEV_CHECKOUT (skip update check)"; exit 0; }
copy_install=0
if [ -f "$root/.istifactory-version" ]; then copy_install=1; installed="$(tr -d '[:space:]' < "$root/.istifactory-version")"; else installed="$(basename "$root")"; fi
[ -z "$installed" ] && { echo "STATUS: CHECK_SKIPPED (unknown installed version)"; exit 0; }
remote="$(gh api "repos/$repo/commits/main" -q .sha 2>/dev/null)"
[ -z "$remote" ] && { echo "STATUS: CHECK_SKIPPED (gh unavailable, offline or no access)"; exit 0; }
case "$remote" in "$installed"*) echo "STATUS: UP_TO_DATE ($installed)"; exit 0;; esac
if [ "$copy_install" = 1 ]; then
  echo "STATUS: UPDATE_AVAILABLE installed=${installed:0:12} remote=${remote:0:12} (copy install: tell the user to pull the IstiFactory clone and re-run scripts/install-antigravity.sh or .ps1)"
else
  (claude plugin marketplace update istifactory && claude plugin update istifactory@istifactory) >/dev/null 2>&1
  echo "STATUS: UPDATE_AVAILABLE installed=$installed remote=${remote:0:12} (plugin updated on disk; applies after restart)"
fi
echo "READ_LATEST: gh api repos/$repo/contents/skills/istifactory/<file>.md -H 'Accept: application/vnd.github.raw'"
