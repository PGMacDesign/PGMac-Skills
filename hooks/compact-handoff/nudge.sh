#!/bin/sh
# PostToolUse runs after every tool call. Starting Python each time would slow
# every call, so this checks for a pending handoff request in shell first and
# hands off to compact_handoff.py only when one exists. The folder must match
# PENDING_DIR in compact_handoff.py.
pending="${COMPACT_HANDOFF_HOME:-${CLAUDE_CONFIG_DIR:-$HOME/.claude}/compact-handoff}/pending"
[ -n "$(ls -A "$pending" 2>/dev/null)" ] || exit 0
exec python3 "$(dirname "$0")/compact_handoff.py" nudge
