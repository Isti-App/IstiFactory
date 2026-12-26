#!/usr/bin/env bash
# SessionStart hook. Two jobs, neither can fail the session:
#  1. Notice: if the loaded version (this plugin folder's name = commit SHA prefix) is older than main on GitHub,
#     print a JSON message that Claude Code shows to the user, listing what changed.
#  2. Update: refresh the marketplace and plugin in the background, at most once per hour. Applies on restart.
repo="Isti-App/IstiFactory"
root="$(cd "$(dirname "$0")/.." && pwd)"

if [ ! -e "$root/.git" ] && command -v gh >/dev/null 2>&1; then
  installed="$(basename "$root")"
  remote="$(timeout 5 gh api "repos/$repo/commits/main" -q .sha 2>/dev/null)"
  case "$remote" in
    ""|"$installed"*) ;;   # offline, or already current
    *)
      subjects="$(timeout 5 gh api "repos/$repo/compare/$installed...main" -q '[.commits[].commit.message | split("\n")[0]] | reverse | .[:6][]' 2>/dev/null)"
      for py in python3 python; do
        command -v "$py" >/dev/null 2>&1 || continue
        INSTALLED="$installed" REMOTE="${remote:0:7}" SUBJECTS="$subjects" "$py" - <<'PY'
import json, os
installed, remote = os.environ["INSTALLED"][:7], os.environ["REMOTE"]
subjects = [s for s in os.environ.get("SUBJECTS", "").splitlines() if s.strip()]
text = f"IstiFactory has a new version ({installed} -> {remote}). It is being downloaded now and loads after you restart Claude Code."
if subjects:
    text += "\nWhat changed:\n" + "\n".join(f"- {s}" for s in subjects)
print(json.dumps({
    "systemMessage": text,
    "hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": "The IstiFactory plugin is outdated (" + installed + " -> " + remote + "); the user was already told to restart Claude Code. Mention it in one line only if they start IstiFactory work in this session.",
    },
}))
PY
        break
      done
      ;;
  esac
fi

stamp="${CLAUDE_PLUGIN_DATA:-$HOME/.claude}/istifactory-last-update"
mkdir -p "$(dirname "$stamp")" 2>/dev/null
now=$(date +%s)
last=$(cat "$stamp" 2>/dev/null || echo 0)
if [ $((now - last)) -ge 3600 ] && command -v claude >/dev/null 2>&1; then
  echo "$now" > "$stamp"
  (claude plugin marketplace update istifactory && claude plugin update istifactory@istifactory) >/dev/null 2>&1 &
fi
exit 0
