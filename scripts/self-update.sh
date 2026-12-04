#!/usr/bin/env bash
# SessionStart hook: refresh the IstiFactory marketplace and plugin in the background.
# Throttled to once per hour; never blocks or fails the session. New versions apply on the next restart.
stamp="${CLAUDE_PLUGIN_DATA:-$HOME/.claude}/istifactory-last-update"
mkdir -p "$(dirname "$stamp")" 2>/dev/null
now=$(date +%s)
last=$(cat "$stamp" 2>/dev/null || echo 0)
if [ $((now - last)) -ge 3600 ] && command -v claude >/dev/null 2>&1; then
  echo "$now" > "$stamp"
  (claude plugin marketplace update istifactory && claude plugin update istifactory@istifactory) >/dev/null 2>&1 &
fi
exit 0
