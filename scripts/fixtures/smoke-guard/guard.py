#!/usr/bin/env python3
"""Test fixture: denies a Bash command containing "smoke-deny". Fails open."""
import json
import sys

try:
    command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
except Exception:
    sys.exit(0)

if isinstance(command, str) and "smoke-deny" in command:
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": "smoke-guard blocked this command.",
            }
        },
        sys.stdout,
    )
sys.exit(0)
