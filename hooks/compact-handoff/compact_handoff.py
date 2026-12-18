#!/usr/bin/env python3
"""
compact-handoff: back up the auto-compaction summary with a model-written handoff document.

Subcommands, one per hook event:
    gate   PreCompact   hold auto-compaction until a valid handoff file exists
    stop   Stop         refuse to end the turn until the handoff is written
    nudge  PostToolUse  deliver the same ask once, mid-turn, for long autonomous runs
    load   SessionStart archive the handoff and print it into the compacted context

Fails OPEN. Any exception exits 0 with no output, which lets compaction proceed
with its normal summary, so a crash here costs the handoff, never the context.
With no auto-compact window set, it uses Claude Code's per-model default.
README.md holds the design; tests/invariants.py holds the invariants.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time
import urllib.parse

CLAUDE_DIR = os.path.expanduser(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude")
HOME = os.path.expanduser(os.environ.get("COMPACT_HANDOFF_HOME") or os.path.join(CLAUDE_DIR, "compact-handoff"))
STATE_DIR = os.path.join(HOME, "state")
# One empty file per session whose ask has not been delivered mid-turn yet.
# nudge.sh checks this directory in shell so the common case (nothing pending)
# never pays for a Python startup on every tool call; keep the two paths in step.
PENDING_DIR = os.path.join(HOME, "pending")
LOG = os.path.join(HOME, "log.jsonl")

MIN_BYTES = int(os.environ.get("COMPACT_HANDOFF_MIN_BYTES", "500"))
# Tokens the context may grow past its size at the first block before the gate
# gives up. Kept small because on a 200K model the default auto-compact point
# already sits close to the hard limit.
GIVE_UP_MARGIN = int(os.environ.get("COMPACT_HANDOFF_GIVE_UP_MARGIN", "30000"))
# The margin alone can't end a hold on a 200K model: a first block near 170K
# would need a response past the context limit. So the gate also gives up
# after this many blocks (Claude Code can run the check twice per response,
# so about three responses), or once the context is within CONTEXT_HEADROOM
# tokens of the model's limit.
GIVE_UP_BLOCKS = 6
CONTEXT_HEADROOM = 20_000

# Smallest auto-compact window Claude Code accepts (autoCompactWindow range).
MIN_WINDOW = 100_000
# The parent's last response must reach main_thread_floor() for a PreCompact to
# count as the main thread's. Claude Code checks for compaction once the next
# request would pass the lower of about 82% of the window (where it starts
# preparing the summary early) and the window minus about 33K: observed at
# 62K-65K on a 100K window, 250K on 300K and 486K-497K on 600K. If that first
# check is let through, the early summary is applied later with no further
# check, so the floor sits below it: the lower of this share of the window
# and the window minus MAIN_THREAD_SLACK. A floor that low also covers sizes
# where a subagent compacts with the parent large (416K on 500K), so a request
# opens only while no subagent is active at all.
MAIN_THREAD_FRACTION = 0.78
MAIN_THREAD_SLACK = int(os.environ.get("COMPACT_HANDOFF_MAIN_SLACK", "45000"))
# A subagent transcript written this recently counts as active when deciding
# whose compaction a PreCompact is.
SUBAGENT_ACTIVE_SECS = 120
TRANSCRIPT_TAIL_BYTES = 4 * 1024 * 1024


def log(event, **fields):
    try:
        os.makedirs(HOME, exist_ok=True)
        with open(LOG, "a") as f:
            f.write(json.dumps({"ts": round(time.time(), 3), "event": event, **fields}) + "\n")
    except OSError:
        pass


def state_path(sid):
    return os.path.join(STATE_DIR, f"{sid}.json")


def read_state(sid):
    try:
        with open(state_path(sid)) as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def write_state(state):
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = state_path(state["session_id"]) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, state_path(state["session_id"]))


def set_pending_marker(sid, on):
    p = os.path.join(PENDING_DIR, sid)
    if on:
        os.makedirs(PENDING_DIR, exist_ok=True)
        open(p, "a").close()
    else:
        try:
            os.remove(p)
        except FileNotFoundError:
            pass


def delete_state(sid):
    set_pending_marker(sid, False)
    try:
        os.remove(state_path(sid))
    except FileNotFoundError:
        pass


def handoff_valid(state):
    try:
        st = os.stat(state["path"])
    except OSError:
        return False
    # Compare against the request time so a leftover file from an earlier cycle
    # can never unlock this one. One second of slack covers coarse filesystem mtimes.
    return st.st_size >= MIN_BYTES and st.st_mtime >= state["requested_at"] - 1


def last_response(transcript_path):
    """(API message id, context tokens) of the newest main-thread response, or (None, None)."""
    try:
        size = os.path.getsize(transcript_path)
        with open(transcript_path, "rb") as f:
            f.seek(max(0, size - TRANSCRIPT_TAIL_BYTES))
            lines = f.read().decode("utf-8", errors="ignore").splitlines()
    except (OSError, TypeError):
        return None, None
    for line in reversed(lines):
        if '"usage"' not in line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        msg = (entry.get("message") or {}) if entry.get("type") == "assistant" else {}
        usage = msg.get("usage")
        if usage:
            # The response's own output is in the context for the next request too.
            tokens = (
                usage.get("input_tokens", 0)
                + usage.get("cache_read_input_tokens", 0)
                + usage.get("cache_creation_input_tokens", 0)
                + usage.get("output_tokens", 0)
            )
            return msg.get("id"), tokens
    return None, None


def session_model(transcript_path):
    """Model of the newest main-thread response, or None.

    Hook inputs carry no model field, and the per-model auto-compact window
    (`/autocompact` saves it under modelSettings) depends on it, so it is read from
    the transcript. Synthetic entries (errors, interrupts) name no real model.
    """
    try:
        size = os.path.getsize(transcript_path)
        with open(transcript_path, "rb") as f:
            f.seek(max(0, size - TRANSCRIPT_TAIL_BYTES))
            lines = f.read().decode("utf-8", errors="ignore").splitlines()
    except (OSError, TypeError):
        return None
    for line in reversed(lines):
        if '"model"' not in line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get("type") != "assistant":
            continue
        model = (entry.get("message") or {}).get("model")
        if isinstance(model, str) and model and not model.startswith("<"):
            return model
    return None


def canonical_model(name):
    """`us.anthropic.claude-opus-5-5-20260101-v1:0`, `claude-opus-5-5@20260101` and
    `claude-opus-5-5[1m]` all become `claude-opus-5-5`, the form Claude Code writes
    modelSettings keys in. Aliases such as `opus` pass through unchanged and only
    match a key spelled the same way.
    """
    n = name.strip().lower().replace("[1m]", "")
    i = n.find("claude-")
    if i > 0:
        n = n[i:]
    n = n.split("@")[0]
    n = re.sub(r"-v\d+(:\d+)?$", "", n)
    return re.sub(r"-\d{8}$", "", n)


def model_window(settings, model):
    """This file's autoCompactWindow for the model: its modelSettings entry, else the top level."""
    if model:
        want = canonical_model(model)
        per_model = settings.get("modelSettings")
        if isinstance(per_model, dict):
            for key, entry in per_model.items():
                if isinstance(entry, dict) and "autoCompactWindow" in entry and canonical_model(key) == want:
                    return entry["autoCompactWindow"]
    return settings.get("autoCompactWindow")


def read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# Claude Code's default auto-compact window, used when none is set or it is
# "auto": 400K on models with a native 1M context, 200K on older models, which
# have a 200K context unless run with extended context ([1m]). New models get
# the 1M default, so only the older families are listed.
DEFAULT_WINDOW = 400_000
OLDER_MODEL_WINDOW = 200_000
# (family, first version with a native 1M context). Sonnet and Haiku before
# these, and the claude-3 era, have a 200K context.
NATIVE_1M_FROM = {"opus": (4, 7), "sonnet": (5, 0), "haiku": (5, 5)}


def older_model(model):
    """True for models whose context is 200K: Opus before 4.7, Sonnet before 5,
    Haiku before 5.5, and the claude-3 era, unless run with extended context
    ([1m]). Unknown or newer names count as current."""
    if not model or "[1m]" in model.lower():
        return False
    name = canonical_model(model)
    if re.match(r"claude-\d", name):
        return True  # claude-3-7-sonnet and its era
    m = re.match(r"claude-(opus|sonnet|haiku)-(\d+)(?:-(\d+))?", name)
    if not m:
        return False
    version = (int(m.group(2)), int(m.group(3) or 0))
    return version < NATIVE_1M_FROM[m.group(1)]


def model_context(model):
    """The model's context size: 200K for older models, else 1M."""
    return OLDER_MODEL_WINDOW if older_model(model) else 1_000_000


def near_context_limit(tokens, transcript_path):
    if tokens is None:
        return False
    return tokens >= model_context(session_model(transcript_path)) - CONTEXT_HEADROOM


def parse_window(value):
    """Tokens for a window setting, or None for unset, "auto" or unreadable.
    Like Claude Code, a bare number from 100 to 1000 means thousands."""
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    return n * 1000 if 100 <= n <= 1000 else n


def compact_threshold(data, transcript_path=None):
    """Token count where auto-compaction fires for this session.

    Mirrors Claude Code: CLAUDE_CODE_AUTO_COMPACT_WINDOW first, then the highest-
    precedence settings file that sets a window for the session's model, where a
    modelSettings entry for that model (what /autocompact saves) beats the same
    file's top-level value, then Claude Code's per-model default. The window is
    capped at the model's context, as Claude Code caps it. Returns None only when
    the session's model can't be read, so the floor can't be placed.
    """
    model = session_model(transcript_path or data.get("transcript_path"))
    window = parse_window(os.environ.get("CLAUDE_CODE_AUTO_COMPACT_WINDOW"))
    if window is None:
        project = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ""
        for p in (
            os.path.join(project, ".claude", "settings.local.json"),
            os.path.join(project, ".claude", "settings.json"),
            os.path.join(CLAUDE_DIR, "settings.json"),
        ):
            value = model_window(read_json(p), model)
            if value is not None:
                window = parse_window(value)  # "auto" here means the default
                break
    older = older_model(model)
    if window is None:
        if model is None:
            return None
        window = OLDER_MODEL_WINDOW if older else DEFAULT_WINDOW
    window = max(MIN_WINDOW, window)
    if older:
        window = min(window, OLDER_MODEL_WINDOW)
    pct = os.environ.get("CLAUDE_AUTOCOMPACT_PCT_OVERRIDE")
    if pct and pct.isdigit() and 0 < int(pct) < 100:
        window = window * int(pct) // 100
    return window


def main_thread_floor(threshold):
    return min(threshold * MAIN_THREAD_FRACTION, threshold - MAIN_THREAD_SLACK)


def subagent_active(transcript_path):
    """True when any subagent transcript under <session>/subagents/ was written recently."""
    if not transcript_path:
        return False
    d = os.path.join(os.path.splitext(transcript_path)[0], "subagents")
    try:
        names = [n for n in os.listdir(d) if n.endswith(".jsonl")]
    except OSError:
        return False
    now = time.time()
    for name in names:
        try:
            if now - os.path.getmtime(os.path.join(d, name)) <= SUBAGENT_ACTIVE_SECS:
                return True
        except OSError:
            continue
    return False


def below_main_floor(state, data):
    """True when the main thread's own context is too small for this request to be its own.

    A request is only opened with the parent near its threshold, and the parent's
    context only grows until it compacts, so a parent below the floor means the
    request came from a subagent's compaction, or outlived its compaction.
    """
    if state.get("live_check"):
        # Planted by the setup skill's live_check.py to prove the hooks fire, in a
        # session that is nowhere near compaction.
        return False
    transcript = data.get("transcript_path") or state.get("transcript_path")
    threshold = compact_threshold(data, transcript)
    if threshold is None:
        return True  # the window was unset after the request opened: fall back to plain compaction
    _, tokens = last_response(transcript)
    return tokens is not None and tokens < main_thread_floor(threshold)


def cancel_request(state, event):
    sid = state["session_id"]
    partial = archive(state["path"], sid) if os.path.exists(state["path"]) else None
    delete_state(sid)
    log(event, sid=sid, status=state["status"], partial=partial)


# The handoff content rules, copied from Matt Pocock's `handoff` skill
# (github.com/mattpocock/skills, skills/productivity/handoff/SKILL.md), MIT
# licensed; its notice is in THIRD_PARTY_NOTICES.md. They're inlined rather than
# invoked because that skill can't be called by the model and may not be
# installed. Its save-location and arguments lines are left out: the hook names
# the path, and the next session is this one after compaction.
HANDOFF_RULES = (
    "Write a handoff document summarising the current conversation so a fresh agent can continue the work.\n\n"
    "Start the document with the date and time you wrote it, and tell the next agent that every claim was "
    "true then but may have moved on: check any state (branches, PRs, issues) before acting on it.\n\n"
    "Include a \"suggested skills\" section in the document, naming which skills the next agent should call "
    "the Skill tool for.\n\n"
    "Do not duplicate content already captured in other artifacts (specs, plans, ADRs, issues, commits, "
    "diffs). Reference them by path or URL instead.\n\n"
    "Redact any sensitive information, such as API keys, passwords, or personally identifiable information.\n\n"
)


def ask_text(path):
    return (
        "[compact-handoff] Auto-compaction is on hold until you write a handoff document. "
        "Do this now, before any other work.\n\n"
        + HANDOFF_RULES
        + "The next session is this one after compaction, picking up the task in progress. "
        "Tailor the document to that.\n\n"
        f"Save it with a single Write tool call to exactly: {path}\n"
        "Then continue the task. Compaction proceeds once the file exists, and the document is "
        "loaded back into your context right after."
    )


def emit(obj):
    sys.stdout.write(json.dumps(obj))


def cmd_gate(data):
    sid = data.get("session_id")
    if not sid or data.get("trigger") != "auto" or data.get("agent_id"):
        return
    # A subagent's auto-compaction fires PreCompact with the parent's session_id,
    # the parent's transcript_path, and no agent_id. Gating it would starve the
    # subagent (the parent's context never grows while it waits, so the margin
    # never trips) and ask the parent for a handoff it doesn't need. Three checks
    # tell them apart, all erring toward "not main thread", which just means no
    # handoff this time:
    #   - the parent's own context must be near its threshold to open a request
    #   - no subagent may be active when a request opens
    #   - a gate call that sees the same newest response as the previous one,
    #     while a subagent is active, is the subagent's. Claude Code can run the
    #     check twice between two main-thread responses (once before the tool
    #     runs, once before the next request), so a repeat alone isn't enough
    # Each decision is recorded in last_allow, so the loader can tell whose
    # compaction it is running after.
    msg_id, now = last_response(data.get("transcript_path"))
    state = read_state(sid)
    if state is None:
        threshold = compact_threshold(data)
        if threshold is None:
            log("gate_skip_no_window", sid=sid, now=now)
            return
        if now is None or now < main_thread_floor(threshold):
            log("gate_skip_not_main", sid=sid, now=now, threshold=threshold)
            return
        if subagent_active(data.get("transcript_path")):
            log("gate_skip_subagent", sid=sid, now=now)
            return
        if near_context_limit(now, data.get("transcript_path")):
            log("gate_skip_near_limit", sid=sid, now=now)
            return
        path = os.path.join(data.get("cwd") or os.getcwd(), f".claude-handoff-{sid}.md")
        state = {
            "session_id": sid,
            "status": "pending",
            "path": path,
            "requested_at": time.time(),
            "first_usage": now,
            "last_seen": msg_id,
            "transcript_path": data.get("transcript_path"),
            "blocks": 1,
            "delivered": False,
        }
        write_state(state)
        set_pending_marker(sid, True)
        log("gate_block_first", sid=sid, path=path, first_usage=now, threshold=threshold)
        emit({"decision": "block", "reason": f"compact-handoff: holding auto-compaction until a handoff is written to {path}"})
        return
    # The not-main checks run before the document check: otherwise a subagent
    # compacting while a valid handoff waits would release it, and its loader
    # would print the main thread's handoff into the subagent.
    # While any subagent is active, a compaction can't be told apart from the
    # main thread's (a subagent's arrives under the parent's session ID, after
    # whatever the parent last said), so it's let through as someone else's
    # without releasing or using up the request. With none active it's the
    # main thread's, even when it sees the same newest response as the last
    # call: Claude Code can check twice between two main-thread responses.
    transcript = data.get("transcript_path")
    sub = subagent_active(transcript)
    if msg_id is None or sub:
        state["last_allow"] = "other"
        write_state(state)
        log("gate_skip_subagent" if sub else "gate_skip_unreadable", sid=sid, msg_id=msg_id)
        return
    state["last_seen"] = msg_id
    if state["status"] != "pending":
        state["last_allow"] = "main"
        write_state(state)
        log("gate_allow", sid=sid, status=state["status"])
        return
    if handoff_valid(state):
        state["status"] = "ready"
        state["last_allow"] = "main"
        write_state(state)
        set_pending_marker(sid, False)
        log("gate_allow", sid=sid, status="ready")
        return
    past_margin = state.get("first_usage") is not None and now is not None and now > state["first_usage"] + GIVE_UP_MARGIN
    too_many = state.get("blocks", 0) >= GIVE_UP_BLOCKS
    if past_margin or too_many or near_context_limit(now, transcript):
        state["status"] = "failed"
        state["last_allow"] = "main"
        write_state(state)
        set_pending_marker(sid, False)
        reason = "margin" if past_margin else "blocks" if too_many else "context_limit"
        log("gate_give_up_" + reason, sid=sid, first_usage=state["first_usage"], now=now, blocks=state.get("blocks"))
        return
    state["blocks"] = state.get("blocks", 0) + 1
    write_state(state)
    log("gate_block", sid=sid, blocks=state["blocks"], now=now)
    emit({"decision": "block", "reason": f"compact-handoff: still waiting for the handoff at {state['path']}"})


def cmd_stop(data):
    sid = data.get("session_id")
    state = read_state(sid) if sid else None
    if not state or state["status"] != "pending":
        return
    # The floor check comes before the document check: a main compaction let
    # through while a subagent ran leaves a written handoff pending, and the
    # parent's context is then below the floor. Cancelling it here keeps that
    # handoff from loading, stale, after the next compaction.
    if below_main_floor(state, data):
        cancel_request(state, "stop_cancel_not_main")
        return
    if handoff_valid(state):
        return
    if os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").startswith("sdk"):
        # Headless (claude -p, the SDK): blocking Stop makes the model reply
        # again after writing the handoff, and that later reply replaces the
        # run's result. Give up instead, keeping the record (and its block
        # count) so the next compaction runs plain; the mid-turn ask still works.
        state["status"] = "failed"
        write_state(state)
        set_pending_marker(sid, False)
        log("stop_give_up_headless", sid=sid)
        return
    if data.get("stop_hook_active"):
        # The ask already went out once this turn and the file still isn't there.
        # Blocking again risks an endless stop loop, so give up and let the next
        # compaction write a normal summary.
        state["status"] = "failed"
        write_state(state)
        set_pending_marker(sid, False)
        log("stop_give_up", sid=sid)
        return
    log("stop_block", sid=sid)
    emit({"decision": "block", "reason": ask_text(state["path"])})


def prune_stale_markers(max_age=86400):
    # A session that dies while a request is pending never reaches the loader, so
    # its marker would make every later tool call in every session pay for a
    # Python startup. Nothing is lost by dropping it: the marker only gates the
    # mid-turn ask, and the state record is untouched.
    try:
        for name in os.listdir(PENDING_DIR):
            p = os.path.join(PENDING_DIR, name)
            if time.time() - os.path.getmtime(p) > max_age:
                os.remove(p)
    except OSError:
        pass


def cmd_nudge(data):
    prune_stale_markers()
    if data.get("agent_id"):
        # Subagent tool calls fire PostToolUse too; the ask belongs to the main thread.
        return
    sid = data.get("session_id")
    state = read_state(sid) if sid else None
    if not state or state["status"] != "pending":
        if sid:
            set_pending_marker(sid, False)
        return
    if below_main_floor(state, data):  # before the document check, as in cmd_stop
        cancel_request(state, "nudge_cancel_not_main")
        return
    if state.get("delivered") or handoff_valid(state):
        set_pending_marker(sid, False)
        return
    state["delivered"] = True
    write_state(state)
    set_pending_marker(sid, False)
    log("nudge", sid=sid)
    emit({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": ask_text(state["path"])}})


def freedesktop_trash(path, name):
    """Move into the freedesktop.org trash that Linux desktops use, with the
    .trashinfo file the spec requires so the file manager can restore it."""
    base = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "Trash")
    if not os.path.isdir(base):
        raise OSError("no trash folder")  # a server or container: use the temp folder
    files, info = os.path.join(base, "files"), os.path.join(base, "info")
    os.makedirs(files, exist_ok=True)
    os.makedirs(info, exist_ok=True)
    info_path = os.path.join(info, name + ".trashinfo")
    with open(info_path, "x") as f:
        f.write(
            "[Trash Info]\n"
            f"Path={urllib.parse.quote(os.path.abspath(path))}\n"
            f"DeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n"
        )
    try:
        return shutil.move(path, os.path.join(files, name))
    except OSError:
        os.remove(info_path)
        raise


def private_temp_dir():
    """A folder only this user can read, inside the OS temp folder. On Linux the
    temp folder is shared, and a handoff holds conversation details."""
    d = os.path.join(tempfile.gettempdir(), f"compact-handoff-{os.getuid() if hasattr(os, 'getuid') else 'user'}")
    os.makedirs(d, mode=0o700, exist_ok=True)
    st = os.lstat(d)
    if not os.path.isdir(d) or os.path.islink(d) or (hasattr(os, "getuid") and st.st_uid != os.getuid()):
        raise OSError("temp archive folder isn't ours")
    os.chmod(d, 0o700)
    return d


def archive_targets():
    """Where a used handoff goes, in order: COMPACT_HANDOFF_ARCHIVE if set, else the
    platform's trash (macOS ~/.Trash, the freedesktop trash on Linux), then the
    OS temp folder (a private folder inside it). Windows' Recycle Bin needs its
    shell API, so it gets the temp folder."""
    override = os.environ.get("COMPACT_HANDOFF_ARCHIVE")
    if override:
        targets = [os.path.expanduser(p) for p in override.split(os.pathsep) if p]
    elif sys.platform == "darwin":
        targets = [os.path.expanduser("~/.Trash")]
    elif sys.platform.startswith("linux"):
        targets = [freedesktop_trash]
    else:
        targets = []
    return targets + [private_temp_dir]


def archive(path, sid):
    name = f"{time.strftime('%Y%m%d-%H%M%S')}-claude-handoff-{sid}.md"
    try:
        os.chmod(path, 0o600)  # it holds conversation details; keep it private wherever it lands
    except OSError:
        pass
    for target in archive_targets():
        try:
            if target is private_temp_dir:
                target = private_temp_dir()
            elif callable(target):
                return target(path, name)
            if not os.path.isdir(target):
                continue
            dest = os.path.join(target, name)
            shutil.move(path, dest)
            return dest
        except OSError:
            continue
    return path


def cmd_load(data):
    sid = data.get("session_id")
    if not sid or data.get("source") != "compact":
        return
    state = read_state(sid)
    if state is None:
        return
    # A subagent's compaction fires SessionStart with the parent's session_id too.
    # Acting on it would hand the subagent the main thread's handoff (or a recovery
    # notice pointing at the parent's transcript) and delete the parent's record.
    if data.get("agent_id") or state.get("last_allow") == "other":
        log("load_skip_not_main", sid=sid, status=state["status"], agent_id=data.get("agent_id"))
        return
    if handoff_valid(state):
        with open(state["path"]) as f:
            content = f.read()
        age_min = int((time.time() - os.path.getmtime(state["path"])) // 60)
        dest = archive(state["path"], sid)
        delete_state(sid)
        log("load", sid=sid, archived=dest, bytes=len(content), age_min=age_min)
        sys.stdout.write(
            f"[compact-handoff] Handoff document written {age_min} min before this compaction with "
            f"the full conversation in view, archived at {dest}. Use it with the summary above; "
            "for anything that happened after it was written, the summary is newer. The handoff "
            "request is closed: ignore any step in the summary that says to write one. Continue "
            "the task.\n\n" + content
        )
        return
    transcript = data.get("transcript_path") or state.get("transcript_path")
    # An undersized or stale file is not trusted as the handoff, but it may still
    # hold something useful, so archive it rather than leave it in the repo.
    partial = archive(state["path"], sid) if os.path.exists(state["path"]) else None
    delete_state(sid)
    log("load_missing", sid=sid, status=state["status"], partial=partial)
    sys.stdout.write(
        f"[compact-handoff] A handoff was requested before this compaction, but no valid document "
        f"exists at {state['path']}. If the summary above does not already cover the prior work, "
        f"recover it from the full transcript at {transcript} (read its tail) before continuing."
        + (f" A partial handoff was archived at {partial}." if partial else "")
    )


COMMANDS = {"gate": cmd_gate, "stop": cmd_stop, "nudge": cmd_nudge, "load": cmd_load}


def main():
    try:
        cmd = COMMANDS[sys.argv[1]]
        data = json.loads(sys.stdin.read() or "{}")
        cmd(data)
    except Exception as e:  # fail open, see module docstring
        log("error", argv=sys.argv[1:], error=repr(e))
    sys.exit(0)


if __name__ == "__main__":
    main()
