#!/usr/bin/env python3
"""
Prove the compact-handoff hooks fire inside the current Claude Code session.

    live_check.py plant   fake a pending handoff request for this session
    live_check.py clear   remove it again

After `plant`, the next tool call in this session should come back with a
"[compact-handoff] Auto-compaction is on hold..." hook message. That message is
the proof, not a real request: do not write a handoff. Run `clear` in the SAME
turn, before replying, or the Stop hook will refuse to end the turn and ask
for a handoff.
"""
import json
import os
import sys
import time

CLAUDE_DIR = os.path.expanduser(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude")
HOME = os.path.expanduser(os.environ.get("COMPACT_HANDOFF_HOME") or os.path.join(CLAUDE_DIR, "compact-handoff"))
sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
if not sid:
    sys.exit("CLAUDE_CODE_SESSION_ID is not set; run this from a Bash tool call inside Claude Code")
state = os.path.join(HOME, "state", f"{sid}.json")
marker = os.path.join(HOME, "pending", sid)

if sys.argv[1:] == ["plant"]:
    if os.path.exists(state):
        sys.exit(f"a real request is already pending for this session ({state}); not overwriting it")
    os.makedirs(os.path.dirname(state), exist_ok=True)
    os.makedirs(os.path.dirname(marker), exist_ok=True)
    json.dump({
        "session_id": sid, "status": "pending", "live_check": True,
        "path": os.path.join(HOME, f"live-check-{sid}.md"), "requested_at": time.time(),
        "first_usage": None, "last_seen": None, "transcript_path": None, "blocks": 1, "delivered": False,
    }, open(state, "w"))
    open(marker, "a").close()
    print(f"planted for session {sid}; now run any tool call, then `live_check.py clear`")
elif sys.argv[1:] == ["clear"]:
    try:
        s = json.load(open(state))
    except (OSError, ValueError):
        s = {}
    planted = s.get("live_check", False)
    if planted:
        os.remove(state)
    if os.path.exists(marker):
        os.remove(marker)
    since = s.get("requested_at", time.time())
    fired = False
    try:
        for line in open(os.path.join(HOME, "log.jsonl")):
            e = json.loads(line)
            if e.get("sid") == sid and e.get("event") == "nudge" and e.get("ts", 0) >= since:
                fired = True
    except OSError:
        pass
    print(("cleared; " if planted else "nothing planted; ") + ("nudge logged for this session: hooks are live" if fired else "no nudge logged for this session: hooks did NOT fire"))
else:
    sys.exit(__doc__)
