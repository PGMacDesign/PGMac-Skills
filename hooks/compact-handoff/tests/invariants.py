#!/usr/bin/env python3
"""Invariant checks for compact_handoff.py, driven through its real stdin/stdout interface.

Run directly (`python3 invariants.py`) for a PASS/FAIL list, or through
test_invariants.py, which reports each check as a unittest subtest."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "compact_handoff.py")
NUDGE = os.path.join(os.path.dirname(SCRIPT), "nudge.sh")
results = []


def run(cmd, data, env):
    p = subprocess.run([sys.executable, SCRIPT, cmd], input=json.dumps(data), capture_output=True, text=True, env=env)
    assert p.returncode == 0, p.stderr
    return p.stdout


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))


def fresh():
    root = tempfile.mkdtemp(prefix="cht-")
    home = os.path.join(root, "home")
    arch = os.path.join(root, "archive")
    cwd_a = os.path.join(root, "cwdA")
    cwd_b = os.path.join(root, "cwdB")
    for d in (arch, cwd_a, cwd_b):
        os.makedirs(d)
    transcript = os.path.join(root, "t.jsonl")
    write_usage(transcript, 200000)
    tmp = os.path.join(root, "tmp")
    os.makedirs(tmp)
    # TMPDIR keeps the temp-folder archive fallback inside this test's folder.
    env = dict(os.environ, COMPACT_HANDOFF_HOME=home, COMPACT_HANDOFF_ARCHIVE=arch, COMPACT_HANDOFF_GIVE_UP_MARGIN="30000",
               CLAUDE_CODE_AUTO_COMPACT_WINDOW="200000", TMPDIR=tmp, TEMP=tmp, TMP=tmp)
    env.pop("CLAUDE_CONFIG_DIR", None)
    return root, home, arch, cwd_a, cwd_b, transcript, env


COUNTER = [0]
LAST_TOKENS = {}
LAST_MODEL = {}


def write_usage(transcript, tokens, model=None):
    # model=None keeps the transcript's last model; entries without one model old transcripts.
    COUNTER[0] += 1
    LAST_TOKENS[transcript] = tokens
    if model is not None:
        LAST_MODEL[transcript] = model
    msg = {"id": f"msg_{COUNTER[0]}", "usage": {"input_tokens": 5, "cache_read_input_tokens": tokens - 5, "cache_creation_input_tokens": 0}}
    if LAST_MODEL.get(transcript):
        msg["model"] = LAST_MODEL[transcript]
    with open(transcript, "a") as f:
        f.write(json.dumps({"type": "assistant", "message": msg}) + "\n")


def state(home, sid):
    p = os.path.join(home, "state", sid + ".json")
    return json.load(open(p)) if os.path.exists(p) else None


def gate(sid, cwd, transcript, env, trigger="auto", repeat=False, **extra):
    # A main-thread request always follows a new response; a repeat simulates a
    # subagent's PreCompact, which sees the parent's unchanged newest response.
    if not repeat:
        write_usage(transcript, LAST_TOKENS.get(transcript, 200000))
    out = run("gate", {"session_id": sid, "cwd": cwd, "transcript_path": transcript, "trigger": trigger, **extra}, env)
    return json.loads(out)["decision"] if out else "allow"


def write_handoff(path, n=800):
    with open(path, "w") as f:
        f.write("# Handoff\n" + "x" * n)


def subagent_file(T, tokens, age=0):
    d = os.path.join(os.path.splitext(T)[0], "subagents")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "agent-adesigner.jsonl")
    with open(p, "w") as f:
        f.write(json.dumps({"type": "assistant", "message": {"id": "msg_sub", "usage": {"input_tokens": 5, "cache_read_input_tokens": tokens - 5, "cache_creation_input_tokens": 0}}}) + "\n")
    if age:
        t = time.time() - age
        os.utime(p, (t, t))
    return p


def idle_subagents(T):
    """Ages every subagent transcript past SUBAGENT_ACTIVE_SECS: the subagent finished."""
    d = os.path.join(os.path.splitext(T)[0], "subagents")
    for n in (os.listdir(d) if os.path.isdir(d) else []):
        t = time.time() - 600
        os.utime(os.path.join(d, n), (t, t))


SID = "sess-1"

# Request 1: no pointer summary without a document
root, home, arch, A, B, T, env = fresh()
check("req1 first gate blocks", gate(SID, A, T, env) == "block")
path = state(home, SID)["path"]
write_handoff(path)
os.remove(path)
check("req1 marker without file still blocks", gate(SID, A, T, env) == "block")
write_handoff(path, 100)
check("req1 undersized file still blocks", gate(SID, A, T, env) == "block")
write_handoff(path)
check("req1 valid file allows", gate(SID, A, T, env) == "allow" and state(home, SID)["status"] == "ready")

# Request 1b: stale file from before the request never unlocks
root, home, arch, A, B, T, env = fresh()
stale = os.path.join(A, f".claude-handoff-{SID}.md")
write_handoff(stale)
old = time.time() - 3600
os.utime(stale, (old, old))
check("req1b stale file blocks", gate(SID, A, T, env) == "block" and gate(SID, A, T, env) == "block")

# Request 2: liveness via Stop, margin, exception
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
out1 = run("stop", {"session_id": SID, "cwd": A, "stop_hook_active": False}, env)
out2 = run("stop", {"session_id": SID, "cwd": A, "stop_hook_active": True}, env)
check("req2 stop asks once then gives up", json.loads(out1)["decision"] == "block" and out2 == "" and state(home, SID)["status"] == "failed")
check("req2 gate allows after failure", gate(SID, A, T, env) == "allow")

root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
write_usage(T, 220000)
check("req2 within margin still blocks", gate(SID, A, T, env) == "block")
write_usage(T, 231000)
check("req2 past margin allows", gate(SID, A, T, env) == "allow" and state(home, SID)["status"] == "failed")

root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
open(os.path.join(home, "state", SID + ".json"), "w").write("{corrupt")
check("req2 corrupt state fails open", gate(SID, A, T, env) == "allow")

# Request 3: fields frozen across repeated gates
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
s1 = state(home, SID)
write_usage(T, 210000)
gate(SID, B, T, env)
gate(SID, B, T, env)
s2 = state(home, SID)
check("req3 fields frozen", all(s1[k] == s2[k] for k in ("path", "requested_at", "first_usage")) and s2["blocks"] == 3)

# Request 4: terminal states never regress
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
run("stop", {"session_id": SID, "stop_hook_active": False}, env)
run("stop", {"session_id": SID, "stop_hook_active": True}, env)
run("stop", {"session_id": SID, "stop_hook_active": False}, env)
gate(SID, A, T, env)
check("req4 failed stays failed", state(home, SID)["status"] == "failed")

# Request 5: manual and subagent never gated
root, home, arch, A, B, T, env = fresh()
check("req5 manual allows, no record", gate(SID, A, T, env, trigger="manual") == "allow" and state(home, SID) is None)
check("req5 subagent allows, no record", gate(SID, A, T, env, agent_id="ag1") == "allow" and state(home, SID) is None)

# Ask 1: stored path only
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
reason = json.loads(run("stop", {"session_id": SID, "cwd": B, "stop_hook_active": False}, env))["reason"]
check("ask1 stored path", os.path.join(A, f".claude-handoff-{SID}.md") in reason and B not in reason)
check(
    "ask self-contained handoff rules, no skill dependency",
    all(s in reason for s in ("suggested skills", "Reference them by path or URL", "Redact any sensitive information"))
    and "`handoff` skill" not in reason,
)

# Ask 3: normal sessions untouched
root, home, arch, A, B, T, env = fresh()
check("ask3 stop silent w/o record", run("stop", {"session_id": SID, "stop_hook_active": False}, env) == "")
check("ask3 nudge silent w/o record", run("nudge", {"session_id": SID}, env) == "")
gate(SID, A, T, env)
write_handoff(state(home, SID)["path"])
check("ask3 stop silent when file valid", run("stop", {"session_id": SID, "stop_hook_active": False}, env) == "")

# Ask 4: nudge at most once, and pending marker tracks it
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
marker = os.path.join(home, "pending", SID)
had_marker = os.path.exists(marker)
n1 = run("nudge", {"session_id": SID}, env)
n2 = run("nudge", {"session_id": SID}, env)
check("ask4 nudge once", had_marker and "additionalContext" in n1 and n2 == "" and not os.path.exists(marker))

# Load 1 + 3: archive before print, exactly once
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
p = state(home, SID)["path"]
write_handoff(p)
gate(SID, A, T, env)
out = run("load", {"session_id": SID, "source": "compact", "transcript_path": T}, env)
archived = [f for f in os.listdir(arch)]
check("load1 archived and printed", not os.path.exists(p) and len(archived) == 1 and os.path.join(arch, archived[0]) in out and "# Handoff" in out)
check("load3 second load silent", run("load", {"session_id": SID, "source": "compact", "transcript_path": T}, env) == "")

# Load 2: archive fallback
root, home, arch, A, B, T, env = fresh()
env2 = dict(env, COMPACT_HANDOFF_ARCHIVE="/nonexistent-dir-xyz")
gate(SID, A, T, env2)
p = state(home, SID)["path"]
write_handoff(p)
out = run("load", {"session_id": SID, "source": "compact", "transcript_path": T}, env2)
tmp = env2["TMPDIR"]
moved = [l for l in out.splitlines() if f"archived at {os.path.realpath(tmp)}" in l or f"archived at {tmp}" in l]
priv = os.path.join(tmp, f"compact-handoff-{os.getuid()}")
landed = [f for f in os.listdir(priv) if f.endswith(f"claude-handoff-{SID}.md")] if os.path.isdir(priv) else []
check("load2 falls back to a private folder in the temp folder", moved and not os.path.exists(p) and landed)
check("load2 that folder and the file are readable only by this user",
      landed and os.stat(priv).st_mode & 0o777 == 0o700 and os.stat(os.path.join(priv, landed[0])).st_mode & 0o777 == 0o600)

# Load 4: missing doc is loud
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
out = run("load", {"session_id": SID, "source": "compact", "transcript_path": T}, env)
check("load4 recovery notice", T in out and "no valid document" in out and state(home, SID) is None)

# Load 5: own session only
root, home, arch, A, B, T, env = fresh()
gate("s-A", A, T, env)
gate("s-B", A, T, env)
write_handoff(state(home, "s-A")["path"], 900)
with open(state(home, "s-B")["path"], "w") as f:
    f.write("# B doc\n" + "y" * 900)
outA = run("load", {"session_id": "s-A", "source": "compact", "transcript_path": T}, env)
check("load5 own session", "x" * 50 in outA and "B doc" not in outA and state(home, "s-B") is not None)

# Load ignores non-compact sources
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
write_handoff(state(home, SID)["path"])
check("load ignores startup/resume", run("load", {"session_id": SID, "source": "resume"}, env) == "" and state(home, SID) is not None)


# Subagent isolation: PreCompact from a subagent carries the parent's session_id and no agent_id
root, home, arch, A, B, T, env = fresh()
write_usage(T, 61000)
check("sub1 parent below threshold: no request", gate(SID, A, T, env) == "allow" and state(home, SID) is None)
root, home, arch, A, B, T, env = fresh()
check("sub2 main request opens", gate(SID, A, T, env) == "block")
subagent_file(T, 50000)
check("sub2 repeat (subagent) passes, state untouched", gate(SID, A, T, env, repeat=True) == "allow" and state(home, SID)["blocks"] == 1 and state(home, SID)["status"] == "pending")
idle_subagents(T)
check("sub2 next main request still blocks", gate(SID, A, T, env) == "block" and state(home, SID)["blocks"] == 2)
root, home, arch, A, B, T, env = fresh()
env3 = dict(env)
env3.pop("CLAUDE_CODE_AUTO_COMPACT_WINDOW")
proj = os.path.join(root, "proj")
os.makedirs(os.path.join(proj, ".claude"))
json.dump({"autoCompactWindow": 500000}, open(os.path.join(proj, ".claude", "settings.json"), "w"))
env3["CLAUDE_PROJECT_DIR"] = proj
write_usage(T, 300000)
check("sub3 window read from project settings (300K < the 390K floor of 500K)", gate(SID, A, T, env3) == "allow" and state(home, SID) is None)
write_usage(T, 416000)
subagent_file(T, 300000)
check("sub3 416K while a teammate compacts (observed) opens no request", gate(SID, A, T, env3) == "allow" and state(home, SID) is None)
os.utime(os.path.join(os.path.splitext(T)[0], "subagents", "agent-adesigner.jsonl"), (time.time() - 600, time.time() - 600))
write_usage(T, 416000)
check("sub3 the same 416K with no subagent active is the main thread's early check: opens", gate(SID, A, T, env3) == "block")
root, home, arch, A, B, T, env = fresh()
check("sub4 nudge ignores subagent tool calls", gate(SID, A, T, env) == "block" and run("nudge", {"session_id": SID, "agent_id": "a1"}, env) == "" and not state(home, SID)["delivered"])

# Small windows: the check comes at the window minus ~33K (observed 62K-65K on
# 100K), so the floor is the window minus 45K there.
root, home, arch, A, B, T, env = fresh()
env4 = dict(env, CLAUDE_CODE_AUTO_COMPACT_WINDOW="100000")
write_usage(T, 54000)
check("floor 100K window: 54K skips", gate(SID, A, T, env4) == "allow" and state(home, SID) is None)
write_usage(T, 62000)
check("floor 100K window: 62K (observed first check) opens", gate(SID, A, T, env4) == "block")




# Any active subagent keeps a request from opening; an idle one doesn't.
root, home, arch, A, B, T, env = fresh()
subagent_file(T, 300000)
check("sub5 active bigger subagent: no request", gate(SID, A, T, env) == "allow" and state(home, SID) is None)
root, home, arch, A, B, T, env = fresh()
subagent_file(T, 300000, age=600)
check("sub5 idle subagent ignored: request opens", gate(SID, A, T, env) == "block")
root, home, arch, A, B, T, env = fresh()
subagent_file(T, 150000)
check("sub5 smaller active subagent: no request either", gate(SID, A, T, env) == "allow" and state(home, SID) is None)

# A subagent compacting while a valid handoff waits neither releases nor consumes it
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
p = state(home, SID)["path"]
write_handoff(p)
subagent_file(T, 50000)
check("sub6 repeat with valid file: allowed as other, still pending", gate(SID, A, T, env, repeat=True) == "allow" and state(home, SID)["status"] == "pending" and state(home, SID)["last_allow"] == "other")
out = run("load", {"session_id": SID, "source": "compact", "transcript_path": T}, env)
check("sub6 load after a subagent's compaction is silent and keeps record and file", out == "" and state(home, SID) is not None and os.path.exists(p))
idle_subagents(T)
check("sub6 next main request releases", gate(SID, A, T, env) == "allow" and state(home, SID)["status"] == "ready" and state(home, SID)["last_allow"] == "main")
out = run("load", {"session_id": SID, "source": "compact", "transcript_path": T}, env)
check("sub6 main load prints the handoff and closes the request", "# Handoff" in out and "request is closed" in out and state(home, SID) is None)

# Load with agent_id is ignored
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
write_handoff(state(home, SID)["path"])
gate(SID, A, T, env)
check("load ignores agent_id", run("load", {"session_id": SID, "source": "compact", "transcript_path": T, "agent_id": "a1"}, env) == "" and state(home, SID) is not None)

# A request the main thread can't own is cancelled at Stop and nudge, not asked for
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
p = state(home, SID)["path"]
write_handoff(p, 100)
write_usage(T, 100000)
out = run("stop", {"session_id": SID, "transcript_path": T, "stop_hook_active": False}, env)
check("cancel stop below floor: no ask, record gone, partial archived", out == "" and state(home, SID) is None and not os.path.exists(p) and len(os.listdir(arch)) == 1)
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
write_usage(T, 100000)
out = run("nudge", {"session_id": SID, "transcript_path": T}, env)
check("cancel nudge below floor: no ask, record and marker gone", out == "" and state(home, SID) is None and not os.path.exists(os.path.join(home, "pending", SID)))
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
write_usage(T, 205000)
out = run("stop", {"session_id": SID, "transcript_path": T, "stop_hook_active": False}, env)
check("liveness: main above floor is still asked at Stop", json.loads(out)["decision"] == "block" and state(home, SID)["status"] == "pending")

root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
st = state(home, SID)
st["live_check"] = True
json.dump(st, open(os.path.join(home, "state", SID + ".json"), "w"))
write_usage(T, 50000)
out = run("nudge", {"session_id": SID, "transcript_path": T}, env)
check("live_check record is exempt from the floor cancel", "additionalContext" in out and state(home, SID) is not None)


# Per-model window: `/autocompact` saves modelSettings.<model>.autoCompactWindow, which
# Claude Code uses over the same file's top-level value. HOME is redirected so the
# user settings file is a test fixture, never the real one.
def pm_env(root, user=None, project=None, **extra):
    env = dict(os.environ, COMPACT_HANDOFF_HOME=os.path.join(root, "home"), COMPACT_HANDOFF_ARCHIVE=os.path.join(root, "archive"), HOME=os.path.join(root, "fakehome"))
    env.pop("CLAUDE_CODE_AUTO_COMPACT_WINDOW", None)
    env.pop("CLAUDE_CONFIG_DIR", None)
    env.pop("CLAUDE_AUTOCOMPACT_PCT_OVERRIDE", None)
    env.update(extra)
    os.makedirs(os.path.join(root, "fakehome", ".claude"), exist_ok=True)
    proj = os.path.join(root, "proj")
    os.makedirs(os.path.join(proj, ".claude"), exist_ok=True)
    env["CLAUDE_PROJECT_DIR"] = proj
    set_settings(root, user, project)
    return env


def set_settings(root, user=None, project=None):
    for path, body in ((os.path.join(root, "fakehome", ".claude", "settings.json"), user), (os.path.join(root, "proj", ".claude", "settings.json"), project)):
        if body is None:
            if os.path.exists(path):
                os.remove(path)
        else:
            json.dump(body, open(path, "w"))


OPUS = "claude-opus-5-5"
USER_800_OPUS_600 = {"autoCompactWindow": 800000, "modelSettings": {"claude-opus-5": {"effortLevel": "xhigh"}, OPUS: {"effortLevel": "high", "autoCompactWindow": 600000}}}

root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user={"autoCompactWindow": 800000, "modelSettings": {OPUS: {"autoCompactWindow": 500000}}})
write_usage(T, 466000, model=OPUS)
check("pm1 observed case: per-model 500K beats top-level 800K, so a 466K compaction opens a request", gate(SID, A, T, envp) == "block")
root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user=USER_800_OPUS_600)
write_usage(T, 566000, model=OPUS)
check("pm1 per-model 600K: a 566K compaction opens a request", gate(SID, A, T, envp) == "block")
root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user=USER_800_OPUS_600)
write_usage(T, 460000, model=OPUS)
check("pm1 below the 468K floor of a 600K window: no request", gate(SID, A, T, envp) == "allow" and state(home, SID) is None)
write_usage(T, 490000, model=OPUS)
check("pm1 490K on 600K (the observed early check) opens a request", gate(SID, A, T, envp) == "block")

root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user=USER_800_OPUS_600)
write_usage(T, 600000, model="claude-opus-5")
check("pm2 a model whose entry has no window uses the top level (600K < 740K floor)", gate(SID, A, T, envp) == "allow" and state(home, SID) is None)
write_usage(T, 750000)
check("pm2 same model past the 740K floor opens", gate(SID, A, T, envp) == "block")

root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user=USER_800_OPUS_600)
write_usage(T, 600000)
check("pm3 transcript without a model falls back to the top level", gate(SID, A, T, envp) == "allow" and state(home, SID) is None)

root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user=USER_800_OPUS_600, project={"autoCompactWindow": 1000000})
write_usage(T, 600000, model=OPUS)
check("pm4 a higher-precedence file's top level beats a lower file's per-model entry", gate(SID, A, T, envp) == "allow" and state(home, SID) is None)
root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user=USER_800_OPUS_600, project={"autoCompactWindow": 1000000, "modelSettings": {OPUS: {"autoCompactWindow": 200000}}})
write_usage(T, 150000, model=OPUS)
check("pm5 per-model beats top level within one file: 150K below the 160K floor of 200K", gate(SID, A, T, envp) == "allow" and state(home, SID) is None)
write_usage(T, 170000)
check("pm5 170K opens on a 200K per-model window", gate(SID, A, T, envp) == "block")

root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user={"autoCompactWindow": 800000, "modelSettings": {OPUS: {"autoCompactWindow": 600000}}})
write_usage(T, 560000, model="us.anthropic.claude-opus-5-5-20260101-v1:0")
check("pm6 provider and date-suffixed model ids match the canonical key", gate(SID, A, T, envp) == "block")
root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user={"autoCompactWindow": 800000, "modelSettings": {"claude-opus-5": {"autoCompactWindow": 200000}}})
write_usage(T, 560000, model=OPUS)
check("pm6 claude-opus-5 key never applies to claude-opus-5-5", gate(SID, A, T, envp) == "allow" and state(home, SID) is None)

root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user={"autoCompactWindow": 800000, "modelSettings": {OPUS: {"autoCompactWindow": "auto"}}})
write_usage(T, 90000, model=OPUS)
check("pm7 per-model \"auto\" decides: the 400K default, so 90K passes", gate(SID, A, T, envp) == "allow" and state(home, SID) is None)

root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user=USER_800_OPUS_600)
write_usage(T, 466000, model=OPUS)
set_settings(root, user={"autoCompactWindow": 800000, "modelSettings": {OPUS: {"autoCompactWindow": 1000000}}})
check("pm8 a window changed mid-session is read on the next gate (466K < 940K floor)", gate(SID, A, T, envp) == "allow" and state(home, SID) is None)
set_settings(root, user={"autoCompactWindow": 800000, "modelSettings": {OPUS: {"autoCompactWindow": 500000}}})
check("pm8 lowered to 500K, the same context opens", gate(SID, A, T, envp) == "block")

root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user=USER_800_OPUS_600)
write_usage(T, 560000, model=OPUS)
gate(SID, A, T, envp)
out = run("stop", {"session_id": SID, "transcript_path": T, "stop_hook_active": False}, envp)
check("pm9 Stop uses the per-model floor: 560K on 600K is asked, not cancelled", out and json.loads(out)["decision"] == "block" and state(home, SID)["status"] == "pending")

root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user=USER_800_OPUS_600, CLAUDE_CODE_AUTO_COMPACT_WINDOW="1000000")
write_usage(T, 600000, model=OPUS)
check("pm10 CLAUDE_CODE_AUTO_COMPACT_WINDOW still beats every settings file", gate(SID, A, T, envp) == "allow" and state(home, SID) is None)

# No window set: Claude Code's per-model default applies (400K on current
# models, floor 340K; 200K on older ones, floor 160K).
root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user={"theme": "dark"})
write_usage(T, 300000, model=OPUS)
check("def1 no window, current model: 300K is below the 400K default's 312K floor", gate(SID, A, T, envp) == "allow" and state(home, SID) is None)
write_usage(T, 350000, model=OPUS)
check("def2 no window, current model: 350K opens a request", gate(SID, A, T, envp) == "block")
root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user={"autoCompactWindow": "auto"})
write_usage(T, 350000, model=OPUS)
check("def3 a top-level \"auto\" window means the default", gate(SID, A, T, envp) == "block")
root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user={"theme": "dark"})
write_usage(T, 170000, model="claude-sonnet-4-6")
check("def4 no window, older 200K model: 170K opens a request", gate(SID, A, T, envp) == "block")
root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user={"autoCompactWindow": 800000})
write_usage(T, 170000, model="claude-sonnet-4-6")
check("def5 a window past an older model's 200K context is capped to it", gate(SID, A, T, envp) == "block")
root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user={"autoCompactWindow": 500})
write_usage(T, 450000, model=OPUS)
check("def6 a bare 500 means 500K, as in Claude Code", gate(SID, A, T, envp) == "block")
# The model can't be read: the floor can't be placed, so compaction stays plain.
root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user={"theme": "dark"})
with open(T, "w") as f:
    f.write(json.dumps({"type": "assistant", "message": {"id": "m_nomodel", "usage": {"input_tokens": 900000}}}) + "\n")
check("def7 no window and no model in the transcript: no request", gate(SID, A, T, envp, repeat=True) == "allow" and state(home, SID) is None)
# A request that can no longer place its floor is cancelled at the next Stop.
root, home, arch, A, B, T, env = fresh()
envp = pm_env(root, user={"theme": "dark"})
write_usage(T, 350000, model=OPUS)
gate(SID, A, T, envp)
with open(T, "a") as f:
    f.write(json.dumps({"type": "assistant", "message": {"id": "m_nomodel2", "usage": {"input_tokens": 360000}}}) + "\n")
out = run("stop", {"session_id": SID, "transcript_path": T, "stop_hook_active": False}, envp)
check("def8 still asked while the model is known from earlier entries", out and json.loads(out)["decision"] == "block")

# CLAUDE_CONFIG_DIR moves both the state folder and the user settings file.
root, home, arch, A, B, T, env = fresh()
cfg = os.path.join(root, "cfg")
os.makedirs(cfg)
json.dump({"autoCompactWindow": 200000}, open(os.path.join(cfg, "settings.json"), "w"))
envc = dict(env, CLAUDE_CONFIG_DIR=cfg)
for k in ("COMPACT_HANDOFF_HOME", "CLAUDE_CODE_AUTO_COMPACT_WINDOW"):
    envc.pop(k)
check("cfg1 the window is read from CLAUDE_CONFIG_DIR/settings.json", gate(SID, A, T, envc) == "block")
check("cfg2 state lives under CLAUDE_CONFIG_DIR/compact-handoff", state(os.path.join(cfg, "compact-handoff"), SID) is not None)


# nudge.sh: silent with nothing pending, hands off to the script when a request is.
def nudge_sh(data, env):
    p = subprocess.run(["sh", NUDGE], input=json.dumps(data), capture_output=True, text=True, env=env)
    return p.returncode, p.stdout


root, home, arch, A, B, T, env = fresh()
check("sh1 nothing pending: nudge.sh exits 0 silently", nudge_sh({"session_id": SID, "transcript_path": T}, env) == (0, ""))
gate(SID, A, T, env)
code, out = nudge_sh({"session_id": SID, "transcript_path": T}, env)
check("sh2 request pending: nudge.sh delivers the ask", code == 0 and "handoff document" in out and state(home, SID)["delivered"])
check("sh3 the ask carries the copied handoff rules", "suggested skills" in out and "Redact any sensitive information" in out)
envc = dict(env, CLAUDE_CONFIG_DIR=os.path.join(root, "cfg2"))
envc.pop("COMPACT_HANDOFF_HOME")
gate("sess-cfg", A, T, envc)
code, out = nudge_sh({"session_id": "sess-cfg", "transcript_path": T}, envc)
check("sh4 nudge.sh finds the pending folder under CLAUDE_CONFIG_DIR", code == 0 and "handoff document" in out)


# Archive targets: the platform trash, then the temp folder.
sys.path.insert(0, os.path.dirname(SCRIPT))
import compact_handoff as ch  # noqa: E402

root = tempfile.mkdtemp(prefix="cht-")
xdg = os.path.join(root, "xdg")
os.makedirs(os.path.join(xdg, "Trash"))
src = os.path.join(root, "doc.md")
open(src, "w").write("x")
old_xdg = os.environ.get("XDG_DATA_HOME")
os.environ["XDG_DATA_HOME"] = xdg
try:
    dest = ch.freedesktop_trash(src, "n.md")
    info = os.path.join(xdg, "Trash", "info", "n.md.trashinfo")
    check("trash1 freedesktop trash moves the file and writes its .trashinfo",
          dest == os.path.join(xdg, "Trash", "files", "n.md") and os.path.exists(dest) and "Path=" in open(info).read())
    shutil.rmtree(os.path.join(xdg, "Trash"))
    open(src, "w").write("x")
    try:
        ch.freedesktop_trash(src, "m.md")
        check("trash2 no trash folder (a server): refuses so the temp folder is used", False)
    except OSError:
        check("trash2 no trash folder (a server): refuses so the temp folder is used", os.path.exists(src))
finally:
    if old_xdg is None:
        os.environ.pop("XDG_DATA_HOME", None)
    else:
        os.environ["XDG_DATA_HOME"] = old_xdg
old_arch = os.environ.pop("COMPACT_HANDOFF_ARCHIVE", None)
try:
    targets = ch.archive_targets()
    check("trash3 a private temp folder is always the last target", targets[-1] is ch.private_temp_dir)
finally:
    if old_arch is not None:
        os.environ["COMPACT_HANDOFF_ARCHIVE"] = old_arch

# Claude Code can run the compaction check twice between two main-thread
# responses. With no subagent active, the repeat is the main thread's: it keeps
# waiting for the handoff, then releases and loads it.
root, home, arch, A, B, T, env = fresh()
check("rep1 main request opens", gate(SID, A, T, env) == "block")
check("rep1 repeat with no subagent active still holds", gate(SID, A, T, env, repeat=True) == "block" and state(home, SID)["blocks"] == 2)
write_handoff(state(home, SID)["path"])
check("rep1 repeat after the handoff is written releases it", gate(SID, A, T, env, repeat=True) == "allow" and state(home, SID)["status"] == "ready" and state(home, SID)["last_allow"] == "main")
out = run("load", {"session_id": SID, "source": "compact", "transcript_path": T}, env)
check("rep1 and the handoff loads", "Handoff document written" in out)
# A subagent that went quiet more than two minutes ago doesn't count as active.
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
subagent_file(T, 50000, age=600)
check("rep2 a stale subagent transcript doesn't make a repeat a subagent's", gate(SID, A, T, env, repeat=True) == "block")

# The hold always ends: after GIVE_UP_BLOCKS blocks, or near the model's limit,
# even when the token margin can't be reached (a 200K model).
root, home, arch, A, B, T, env = fresh()
envw = dict(env, CLAUDE_CODE_AUTO_COMPACT_WINDOW="200000")
write_usage(T, 165000, model="claude-sonnet-4-6")
decisions = [gate(SID, A, T, envw) for _ in range(8)]
check("give1 six blocks, then compaction goes ahead", decisions[:6] == ["block"] * 6 and decisions[6] == "allow" and state(home, SID)["status"] == "failed")
root, home, arch, A, B, T, env = fresh()
envw = dict(env, CLAUDE_CODE_AUTO_COMPACT_WINDOW="200000")
write_usage(T, 165000, model="claude-sonnet-4-6")
gate(SID, A, T, envw)
write_usage(T, 182000)
check("give2 within 20K of a 200K model's limit, the hold ends", gate(SID, A, T, envw) == "allow" and state(home, SID)["status"] == "failed")
root, home, arch, A, B, T, env = fresh()
envw = dict(env, CLAUDE_CODE_AUTO_COMPACT_WINDOW="200000")
write_usage(T, 185000, model="claude-sonnet-4-6")
check("give3 no request opens already near the model's limit", gate(SID, A, T, envw) == "allow" and state(home, SID) is None)
# Liveness partner: a 1M model at the same size still holds.
root, home, arch, A, B, T, env = fresh()
envw = dict(env, CLAUDE_CODE_AUTO_COMPACT_WINDOW="200000")
write_usage(T, 185000, model=OPUS)
check("give4 a 1M model at 185K still opens a request", gate(SID, A, T, envw) == "block")

# A smaller subagent compacting after the parent's newest response never takes
# the parent's waiting handoff.
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
write_handoff(state(home, SID)["path"])
write_usage(T, 201000)
subagent_file(T, 40000)
check("sub7 a smaller active subagent's compaction after a new parent response is let through as other",
      gate(SID, A, T, env, repeat=True) == "allow" and state(home, SID)["status"] == "pending" and state(home, SID)["last_allow"] == "other")
out = run("load", {"session_id": SID, "source": "compact", "transcript_path": T}, env)
check("sub7 and its loader prints nothing and keeps the parent's handoff", out == "" and os.path.exists(state(home, SID)["path"]))

# Output tokens count toward the context near the model's limit.
root, home, arch, A, B, T, env = fresh()
envw = dict(env, CLAUDE_CODE_AUTO_COMPACT_WINDOW="200000")
with open(T, "a") as f:
    f.write(json.dumps({"type": "assistant", "message": {"id": "m_out", "model": "claude-sonnet-4-6",
            "usage": {"input_tokens": 170000, "output_tokens": 15000}}}) + "\n")
check("out1 170K in plus 15K out on a 200K model is within the headroom: no request", gate(SID, A, T, envw, repeat=True) == "allow" and state(home, SID) is None)

# Headless runs: the end-of-turn ask never blocks, so it can't replace the run's
# result; the request is closed as failed instead. Interactive runs still ask.
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
envh = dict(env, CLAUDE_CODE_ENTRYPOINT="sdk-cli")
out = run("stop", {"session_id": SID, "transcript_path": T, "stop_hook_active": False}, envh)
check("head1 headless Stop doesn't block and closes the request as failed", out == "" and state(home, SID)["status"] == "failed")
check("head1 and the next compaction runs plain", gate(SID, A, T, env) == "allow")
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
envi = dict(env, CLAUDE_CODE_ENTRYPOINT="cli")
out = run("stop", {"session_id": SID, "transcript_path": T, "stop_hook_active": False}, envi)
check("head2 interactive Stop still asks", out and json.loads(out)["decision"] == "block" and state(home, SID)["status"] == "pending")

# A main compaction let through while a subagent ran leaves the written handoff
# pending; once the parent is below the floor, Stop cancels it so it can't load
# stale after the next compaction.
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
hp = state(home, SID)["path"]
write_handoff(hp)
subagent_file(T, 40000)
gate(SID, A, T, env)
check("stale1 the main compaction is let through as other while a subagent runs", state(home, SID)["last_allow"] == "other" and state(home, SID)["status"] == "pending")
idle_subagents(T)
write_usage(T, 40000)
out = run("stop", {"session_id": SID, "transcript_path": T, "stop_hook_active": False}, env)
check("stale1 Stop below the floor cancels it even though the file is valid", out == "" and state(home, SID) is None and not os.path.exists(hp))
write_usage(T, 200000)
check("stale1 the next cycle opens a fresh request instead of releasing the old handoff", gate(SID, A, T, env) == "block" and state(home, SID)["blocks"] == 1)
# Liveness partner: a written handoff above the floor is kept for release.
root, home, arch, A, B, T, env = fresh()
gate(SID, A, T, env)
write_handoff(state(home, SID)["path"])
out = run("stop", {"session_id": SID, "transcript_path": T, "stop_hook_active": False}, env)
check("stale2 a written handoff above the floor stays pending for release", out == "" and state(home, SID)["status"] == "pending")
check("stale2 and the next main check releases it", gate(SID, A, T, env) == "allow" and state(home, SID)["status"] == "ready")

fails = [r for r in results if not r[1]]
if __name__ == "__main__":
    for name, ok, detail in results:
        print(("PASS " if ok else "FAIL ") + name, detail)
    print(f"\n{len(results) - len(fails)}/{len(results)} passed")
    sys.exit(1 if fails else 0)
