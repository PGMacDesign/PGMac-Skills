#!/usr/bin/env python3
"""
Check and set up the optional pieces around the compact-handoff hooks. The
plugin installs the hooks themselves; this script never touches them.

    setup.py check                 report what is and isn't set up; changes nothing
    setup.py window N              set the top-level autoCompactWindow (tokens, 100000-1000000)
    setup.py idle-off              set idleCompaction to false
    setup.py claude-md             append the "Compact instructions" section to the user CLAUDE.md
    setup.py git-exclude           add .claude-handoff-* to the global git excludes
    setup.py remove-claude-md      remove that section again, in its exact installed form
    setup.py doctor [--days N]     classify each recent handoff request against the transcripts; changes nothing

Each action changes only its own piece, and every one is safe to re-run.
settings.json is backed up before any change, and an unparseable one is never
touched. Exit code is 1 if any step reports an error, else 0. Paths follow
CLAUDE_CONFIG_DIR when it is set.
"""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

CLAUDE_DIR = os.path.expanduser(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude")
SETTINGS = os.path.join(CLAUDE_DIR, "settings.json")
CLAUDE_MD = os.path.join(CLAUDE_DIR, "CLAUDE.md")
STATE_HOME = os.path.expanduser(os.environ.get("COMPACT_HANDOFF_HOME") or os.path.join(CLAUDE_DIR, "compact-handoff"))
GITIGNORE_LINE = ".claude-handoff-*"
SECTION_HEADING = "## Compact instructions"
SECTION = """## Compact instructions

Keep uncommitted work, in-progress investigation findings with their evidence, and exact file paths, commands, and error text in full. A hook may load a handoff document right after this summary, so skip general background it would repeat.
"""

results = []


def report(status, component, detail):
    results.append((status, component, detail))


def load_settings():
    if not os.path.exists(SETTINGS):
        return {}, ""
    raw = open(SETTINGS).read()
    return json.loads(raw), raw


def write_settings(data, raw):
    if raw:
        backup = f"{SETTINGS}.bak-compact-handoff-{time.strftime('%Y%m%d-%H%M%S')}"
        shutil.copy2(SETTINGS, backup)
    os.makedirs(CLAUDE_DIR, exist_ok=True)
    tmp = SETTINGS + ".tmp"
    with open(tmp, "w") as f:
        f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, SETTINGS)


def settings_or_error(component):
    try:
        return load_settings()
    except ValueError as e:
        report("error", component, f"{SETTINGS} is not valid JSON ({e}); fix it by hand, nothing written")
        return None, None


def step_prereqs():
    if shutil.which("python3"):
        report("ok", "python3", shutil.which("python3"))
    else:
        report("error", "python3", "not on PATH; every hook runs `python3`, so none of them would work")


# ---------------------------------------------------------------- steps


def step_window(apply, window):
    data, raw = settings_or_error("autoCompactWindow")
    if data is None:
        return
    current = data.get("autoCompactWindow")
    # /autocompact saves per model under modelSettings, and that entry beats the
    # top level for its model, so a top-level-only report can show the wrong number.
    per_model = data.get("modelSettings") if isinstance(data.get("modelSettings"), dict) else {}
    for model, entry in sorted(per_model.items()):
        if isinstance(entry, dict) and "autoCompactWindow" in entry:
            report("ok", f"autoCompactWindow ({model})", f"{entry['autoCompactWindow']} from modelSettings; overrides the top level for this model")
    if window is not None:
        if current == window:
            report("ok", "autoCompactWindow", str(current))
        elif apply:
            data["autoCompactWindow"] = window
            write_settings(data, raw)
            report("changed", "autoCompactWindow", f"{current} -> {window}")
        else:
            report("todo", "autoCompactWindow", f"{current} -> {window}")
        return
    if isinstance(current, int):
        report("ok", "autoCompactWindow", str(current))
    elif os.environ.get("CLAUDE_CODE_AUTO_COMPACT_WINDOW"):
        report("ok", "autoCompactWindow", f"from env CLAUDE_CODE_AUTO_COMPACT_WINDOW={os.environ['CLAUDE_CODE_AUTO_COMPACT_WINDOW']}")
    else:
        top = 'is "auto"' if current == "auto" else "unset"
        report(
            "ok",
            "autoCompactWindow",
            f"top level {top}; models without a /autocompact window use Claude Code's default "
            "(400K on models with a native 1M context, 200K on older ones), and the gate follows it",
        )


def step_idle(apply):
    # Idle compaction summarizes a quiet session with no live turn, so the handoff
    # gate can't ask for a document; turning it off keeps compaction on the gated
    # path. Versions of Claude Code that don't know the key ignore it.
    data, raw = settings_or_error("idleCompaction")
    if data is None:
        return
    current = data.get("idleCompaction")
    if current is False:
        report("ok", "idleCompaction", "false")
    elif apply:
        data["idleCompaction"] = False
        write_settings(data, raw)
        report("changed", "idleCompaction", f"{current} -> false (takes effect in Claude Code 2.1.290 or later)")
    else:
        report("todo", "idleCompaction", f"{current} -> false")


def step_claude_md(apply):
    block = SECTION
    text = open(CLAUDE_MD).read() if os.path.exists(CLAUDE_MD) else ""
    if block.strip() in text:
        report("ok", "CLAUDE.md section", SECTION_HEADING)
        return
    if re.search(rf"^{re.escape(SECTION_HEADING)}\s*$", text, re.M):
        report("warn", "CLAUDE.md section", f"a different '{SECTION_HEADING}' section exists; left as is")
        return
    if not apply:
        report("todo", "CLAUDE.md section", f"append '{SECTION_HEADING}'")
        return
    sep = "" if not text or text.endswith("\n\n") else ("\n" if text.endswith("\n") else "\n\n")
    with open(CLAUDE_MD, "a") as f:
        f.write(sep + block)
    report("changed", "CLAUDE.md section", f"appended '{SECTION_HEADING}' to {CLAUDE_MD}")


def git_excludes_path():
    """(the global excludes file git reads, whether git is installed).

    With core.excludesFile unset, git reads $XDG_CONFIG_HOME/git/ignore, or
    ~/.config/git/ignore. Setting core.excludesFile would make git stop reading
    that file, so this step never sets it: it appends to whichever file git
    already reads. --includes sees a value set through include.path."""
    try:
        out = subprocess.run(["git", "config", "--global", "--includes", "core.excludesFile"],
                             capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:
        return None, False
    if out:
        return os.path.expanduser(out), True
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "git", "ignore"), True


def step_gitignore(apply):
    path, has_git = git_excludes_path()
    if not has_git:
        report("warn", "git excludes", "git not found; skipped")
        return
    lines = open(path).read().splitlines() if os.path.exists(path) else []
    if GITIGNORE_LINE in (l.strip() for l in lines):
        report("ok", "git excludes", f"{GITIGNORE_LINE} in {path}")
        return
    if not apply:
        report("todo", "git excludes", f"add {GITIGNORE_LINE} to {path}")
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as f:
        prefix = "\n" if lines and lines[-1].strip() else ""
        f.write(f"{prefix}# compact-handoff handoff documents\n{GITIGNORE_LINE}\n")
    report("changed", "git excludes", f"{GITIGNORE_LINE} in {path}")


def step_remove_claude_md():
    text = open(CLAUDE_MD).read() if os.path.exists(CLAUDE_MD) else ""
    block = SECTION.strip()
    if block in text:
        new = re.sub(r"\n*" + re.escape(block) + r"\n?", "\n", text, count=1)
        open(CLAUDE_MD, "w").write(new)
        report("changed", "CLAUDE.md section", "removed")
    else:
        report("ok", "CLAUDE.md section", "not present in the installed form; left as is")


# ---------------------------------------------------------------- doctor

# Events that end a request cycle, and what each means on its own.
CYCLE_END = {"load", "load_missing", "stop_cancel_not_main", "nudge_cancel_not_main"}
# The main thread's compaction marker lands a fraction of a second after SessionStart runs.
BOUNDARY_SLACK = 60


def iso_ts(value):
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def compact_boundaries(path):
    """Epoch times of auto-compaction markers in one transcript file."""
    found = []
    try:
        with open(path, errors="ignore") as f:
            for line in f:
                if '"compact_boundary"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                meta = entry.get("compactMetadata") or {}
                if entry.get("subtype") == "compact_boundary" and meta.get("trigger") == "auto":
                    ts = iso_ts(entry.get("timestamp"))
                    if ts:
                        found.append(ts)
    except OSError:
        pass
    return found


def session_files(sid):
    """(main transcript path or None, {subagent file name: path})."""
    mains = glob.glob(os.path.join(CLAUDE_DIR, "projects", "*", f"{sid}.jsonl"))
    if not mains:
        return None, {}
    sub_dir = os.path.join(os.path.splitext(mains[0])[0], "subagents")
    subs = {os.path.basename(p): p for p in glob.glob(os.path.join(sub_dir, "*.jsonl"))}
    return mains[0], subs


def classify(cycle, main_marks, sub_marks):
    start, end, last = cycle["start"], cycle.get("end_ts"), cycle.get("end")
    hi = (end or time.time()) + BOUNDARY_SLACK
    main_hit = any(start <= t <= hi for t in main_marks)
    sub_hit = sorted({name for name, marks in sub_marks.items() if any(start <= t <= hi for t in marks)})
    gave_up = cycle["gave_up"]
    if last is None:
        if not os.path.exists(os.path.join(STATE_HOME, "state", f"{cycle['sid']}.json")):
            return "info", "abandoned: no end event and no state record (session ended or record removed by hand)"
        return "warn", "open: request still pending" + (f"; subagent compactions seen: {', '.join(sub_hit)}" if sub_hit else "")
    if last == "load":
        if main_hit:
            return "ok", "handoff written and loaded after the main thread's compaction"
        return "warn", "handoff loaded, but no main-thread compaction marker found near it" + (f" (subagent: {', '.join(sub_hit)})" if sub_hit else "")
    if last == "load_missing":
        if main_hit:
            return "warn", "missed: the main thread compacted without a handoff" + (f" ({gave_up})" if gave_up else "")
        if sub_hit:
            return "warn", f"false alarm: subagent {', '.join(sub_hit)} compacted and consumed the request"
        return "warn", "load_missing with no compaction marker found"
    return "ok", "cancelled: the request did not belong to the main thread" + (f" (subagent: {', '.join(sub_hit)})" if sub_hit else "")


def step_doctor(days):
    log_path = os.path.join(STATE_HOME, "log.jsonl")
    since = time.time() - days * 86400
    try:
        lines = open(log_path).read().splitlines()
    except OSError:
        report("info", "doctor", f"no log at {log_path}; no request has been made on this machine")
        return
    cycles, skips = [], {}
    open_cycles = {}
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        sid, ev, ts = e.get("sid"), e.get("event"), e.get("ts", 0)
        if ts < since or not sid:
            continue
        if ev in ("gate_skip_subagent", "load_skip_not_main"):
            skips[(sid, ev)] = skips.get((sid, ev), 0) + 1
        if ev == "gate_block_first":
            open_cycles[sid] = {"sid": sid, "start": ts, "gave_up": "", "nudged": False}
            cycles.append(open_cycles[sid])
            continue
        c = open_cycles.get(sid)
        if not c:
            continue
        if ev == "stop_give_up" or str(ev).startswith("gate_give_up_"):
            c["gave_up"] = ev
        if ev == "nudge":
            c["nudged"] = True
        if ev in CYCLE_END:
            c["end"], c["end_ts"] = ev, ts
            del open_cycles[sid]
    if not cycles:
        report("ok", "doctor", f"no handoff requests in the last {days} day(s)")
    files = {}
    for c in cycles:
        if c["sid"] not in files:
            main, subs = session_files(c["sid"])
            files[c["sid"]] = (compact_boundaries(main) if main else [], {n: compact_boundaries(p) for n, p in subs.items()}, main)
        main_marks, sub_marks, main = files[c["sid"]]
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(c["start"]))
        if not main:
            report("warn", f"{when} {c['sid'][:8]}", f"transcript not found under {os.path.join(CLAUDE_DIR, 'projects')}; can't classify")
            continue
        status, detail = classify(c, main_marks, sub_marks)
        report(status, f"{when} {c['sid'][:8]}", detail)
    for (sid, ev), n in sorted(skips.items()):
        report("info", f"{sid[:8]} {ev}", f"{n} time(s): a subagent's compaction was kept away from the main thread's request")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["check", "window", "idle-off", "claude-md", "git-exclude", "remove-claude-md", "doctor"])
    ap.add_argument("value", nargs="?", type=int, help="window: tokens, 100000-1000000")
    ap.add_argument("--days", type=int, default=7, help="doctor: how far back to look (default 7)")
    args = ap.parse_args()

    if args.action == "check":
        step_prereqs()
        step_window(False, None)
        step_idle(False)
        step_claude_md(False)
        step_gitignore(False)
    elif args.action == "window":
        if args.value is None or not 100_000 <= args.value <= 1_000_000:
            ap.error("window needs a value between 100000 and 1000000")
        step_window(True, args.value)
    elif args.action == "idle-off":
        step_idle(True)
    elif args.action == "claude-md":
        step_claude_md(True)
    elif args.action == "git-exclude":
        step_gitignore(True)
    elif args.action == "remove-claude-md":
        step_remove_claude_md()
    else:
        step_doctor(args.days)

    width = max((len(c) for _, c, _ in results), default=0)
    for status, component, detail in results:
        print(f"[{status:7}] {component:<{width}}  {detail}")
    sys.exit(1 if any(s == "error" for s, _, _ in results) else 0)


if __name__ == "__main__":
    main()
