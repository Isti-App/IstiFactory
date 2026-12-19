#!/usr/bin/env bash
# PostToolUse hook entry point: stamps the IstiFactory run heartbeat on every tool call.
# Silent and fail-open: it never blocks a tool, and does nothing outside an IstiFactory project.
here="$(cd "$(dirname "$0")" && pwd)"
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c "import sys" >/dev/null 2>&1; then
    "$candidate" "$here/run_status.py" touch >/dev/null 2>&1
    exit 0
  fi
done
exit 0
