#!/usr/bin/env bash
# SubagentStop hook entry point. Picks the first working Python once, then runs the guard
# and passes its exit code through (2 = keep the agent working). Never blocks on a missing Python.
here="$(cd "$(dirname "$0")" && pwd)"
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c "import sys" >/dev/null 2>&1; then
    exec "$candidate" "$here/agent_stop_guard.py"
  fi
done
echo "istifactory guard: no working Python found, stop allowed" >&2
exit 0
