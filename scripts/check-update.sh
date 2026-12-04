#!/usr/bin/env bash
# Compares the installed plugin version (its cache dir name = commit SHA prefix) with the remote main HEAD.
# Prints one status line for the model to act on. Never fails.
repo="Isti-App/IstiFactory"
root="$(cd "$(dirname "$0")/.." && pwd)"
[ -e "$root/.git" ] && { echo "STATUS: DEV_CHECKOUT (skip update check)"; exit 0; }
installed="$(basename "$root")"
remote="$(gh api "repos/$repo/commits/main" -q .sha 2>/dev/null)"
[ -z "$remote" ] && { echo "STATUS: CHECK_SKIPPED (gh unavailable, offline or no access)"; exit 0; }
case "$remote" in "$installed"*) echo "STATUS: UP_TO_DATE ($installed)"; exit 0;; esac
(claude plugin marketplace update istifactory && claude plugin update istifactory@istifactory) >/dev/null 2>&1
echo "STATUS: UPDATE_AVAILABLE installed=$installed remote=${remote:0:12} (plugin updated on disk; applies after restart)"
echo "READ_LATEST: gh api repos/$repo/contents/skills/istifactory/<file>.md -H 'Accept: application/vnd.github.raw'"
