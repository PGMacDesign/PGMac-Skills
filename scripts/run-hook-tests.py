#!/usr/bin/env python3
"""Runs every hook's tests. Standard library only, so CI installs nothing.

A hook's tests live in hooks/<name>/tests/ and come in two kinds:

- JSON cases (*.json). Each one feeds an input to the hook the way Claude Code
  would: the runner picks the commands from the hook's own hooks.json whose
  event and matcher fit the input, runs them through the shell with
  CLAUDE_PLUGIN_ROOT set to the repo root, and compares the outcome. That
  tests the wiring in hooks.json as well as the script.
- Python unittest files (test_*.py, directly in tests/), for hooks whose behavior depends on state
  that a single input can't set up.

Both run with HOME and the working directory pointed at fresh temporary
folders and a clean environment, so a test can never read or change the real
home directory or Claude Code config, or write into the repo. Unittest files
get the hook folder on PYTHONPATH, so they can import the hook's scripts, and
tests/ needs no __init__.py. A unittest run that finds no tests fails.

Case format:

    {
      "name": "denies a PR body with no pitch line",
      "input": {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                "tool_input": {"command": "gh pr create --body 'x'"}},
      "files": {".github/pull_request_template.md": "..."},
      "home_files": {".config/example.json": "{}"},
      "expect": {"outcome": "deny", "message_contains": ["Elevator pitch"]}
    }

"files" are written under the project folder, which is the working directory
and the input's "cwd". "home_files" are written under the temporary HOME.
Outcomes, counting only what Claude Code honors for the event (see EVENTS):
"deny" (blocked), "ask", "stop" ("continue": false: the turn ends, but a
PreToolUse call is not blocked), "feedback" (PostToolUse exit 2 or block: shown
to Claude, the tool already ran), "error" (a nonzero exit, or a decision the
event ignores), "allow" (everything else) and "none" (no command matched).

Usage: python3 scripts/run-hook-tests.py [hook-folder ...]
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOKS_DIR = ROOT / "hooks"
DEFAULT_TIMEOUT = 60

# The events this runner models, from the Claude Code hooks reference. Each
# lists what its matcher is compared against (None: the event has no matcher
# support, so every group runs), what exit code 2 does, and where its JSON
# decision lives:
#   "permission"  hookSpecificOutput.permissionDecision (allow, deny, ask)
#   "behavior"    hookSpecificOutput.decision.behavior (allow, deny)
#   "block"       top-level "decision": "block"
#   "feedback"    exit 2 and "block" only show feedback; the action already ran
#   None          no decision; output is context at most
# An event missing here is an error, never a guess: the runner only says
# "deny" where Claude Code would actually block. To test a new event, add it
# from the reference first.
EVENTS = {
    "PreToolUse": {"matcher": "tool_name", "exit2": "deny", "decision": "permission"},
    "PermissionRequest": {"matcher": "tool_name", "exit2": None, "decision": "behavior"},
    "PostToolUse": {"matcher": "tool_name", "exit2": "feedback", "decision": "feedback"},
    "PostToolUseFailure": {"matcher": "tool_name", "exit2": None, "decision": None},
    "UserPromptSubmit": {"matcher": None, "exit2": "deny", "decision": "block"},
    "Stop": {"matcher": None, "exit2": "deny", "decision": "block"},
    "SubagentStop": {"matcher": "agent_type", "exit2": "deny", "decision": "block"},
    "SubagentStart": {"matcher": "agent_type", "exit2": None, "decision": None},
    # Blocking compaction needs Claude Code 2.1.105 or newer; older versions run it anyway.
    "PreCompact": {"matcher": "trigger", "exit2": "deny", "decision": "block"},
    "PostCompact": {"matcher": "trigger", "exit2": None, "decision": None},
    "SessionStart": {"matcher": "source", "exit2": None, "decision": None},
    "SessionEnd": {"matcher": "reason", "exit2": None, "decision": None},
    "Notification": {"matcher": "notification_type", "exit2": None, "decision": None},
}

# Most severe first: the combined outcome of several commands is the first of
# these that any of them produced. "stop" is `"continue": false`, which ends
# Claude's turn but, on PreToolUse, does not block the tool call.
SEVERITY = ["deny", "ask", "stop", "feedback", "error", "allow", "none"]


EXACT_MATCHER = re.compile(r"[A-Za-z0-9_|,\s-]+")


def matches(matcher, value):
    """Current Claude Code matcher rules, from the hooks reference: "*", "" or no
    matcher match everything; a matcher of only letters, digits, "_", "-", "|",
    "," and spaces is a list of exact names; anything else is a regex that may
    match anywhere in the value (so `Edit.*` also matches `NotebookEdit`).
    Python's re stands in for JavaScript's RegExp, which agree on the patterns
    hooks use. Older CLIs treat "," and spaces as regex characters, so
    check.mjs refuses name lists separated that way and "|" stays the only
    separator that means the same thing everywhere."""
    if matcher in (None, "", "*"):
        return True
    if value is None:
        return False
    value = str(value)
    if EXACT_MATCHER.fullmatch(matcher):
        return value in {m.strip() for m in re.split(r"[|,]", matcher) if m.strip()}
    try:
        return re.search(matcher, value) is not None
    except re.error:
        return False


def outcome_of(proc, event, is_async=False):
    """Turn one command's exit code and output into (outcome, message), counting
    only what Claude Code honors for this event."""
    result = _outcome(proc.returncode, proc.stdout.strip(), proc.stderr.strip(), event, EVENTS[event])
    # An async hook runs after the action has gone ahead, so it can't block it.
    if is_async and result[0] in ("deny", "ask", "stop"):
        return "error", f'an "async": true hook cannot {result[0]}; Claude Code has already moved on'
    return result


def _outcome(code, out, err, event, spec):
    if code == 2:
        if spec["exit2"] is None:
            hint = "; deny via hookSpecificOutput.decision.behavior" if spec["decision"] == "behavior" else ""
            return "error", f"{event} ignores exit code 2{hint}" + (f": {err}" if err else "")
        return spec["exit2"], err
    if code != 0:
        return "error", err or out
    data = None
    if out.startswith("{"):
        try:
            data = json.loads(out)
        except json.JSONDecodeError:
            data = None
    if not isinstance(data, dict):
        return "allow", out
    specific = data.get("hookSpecificOutput")
    if not isinstance(specific, dict):
        specific = {}
    # Claude Code reads hookSpecificOutput only when it names the event that
    # ran, so a decision without the right hookEventName decides nothing.
    if specific and specific.get("hookEventName") != event:
        return "error", f"hookSpecificOutput.hookEventName is {specific.get('hookEventName')!r}, expected {event!r}"
    # Each event reads its decision from one place. A decision in any other
    # shape is ignored by Claude Code, so it's an error here rather than a pass:
    # otherwise a guard could pass its deny test and still let everything through.
    kind = spec["decision"]
    flat, nested, top = specific.get("permissionDecision"), specific.get("decision"), data.get("decision")
    if flat is not None and kind != "permission":
        return "error", f"{event} ignores hookSpecificOutput.permissionDecision"
    if nested is not None and kind != "behavior":
        return "error", f"{event} ignores hookSpecificOutput.decision"
    if top is not None and kind not in ("block", "feedback"):
        hint = "; use hookSpecificOutput.permissionDecision" if kind == "permission" else ""
        return "error", f'{event} ignores a top-level "decision"{hint}'
    if top is not None and top != "block":
        return "error", f'top-level "decision" must be "block", got {top!r}'

    decision, reason = None, ""
    if kind == "permission":
        decision, reason = flat, specific.get("permissionDecisionReason") or ""
    elif kind == "behavior" and nested is not None:
        if not (isinstance(nested, dict) and nested.get("behavior") in ("allow", "deny")):
            return "error", 'PermissionRequest decision must be {"behavior": "allow" or "deny"}'
        decision, reason = nested["behavior"], nested.get("message") or ""
    elif top == "block":
        decision = "deny" if kind == "block" else "feedback"
    reason = reason or data.get("reason") or data.get("stopReason") or ""
    context = specific.get("additionalContext") or data.get("systemMessage") or ""
    message = "\n".join(x for x in (reason, context) if x)
    if decision in ("deny", "ask", "feedback"):
        return decision, message
    if data.get("continue") is False:
        return "stop", message
    return "allow", message


def write_files(base, files):
    root = base.resolve()
    for rel, content in (files or {}).items():
        path = (base / rel).resolve()
        if not path.is_relative_to(root) or path == root:
            raise ValueError(f"{rel!r} is outside the test's temporary folder")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def run_case(hook_dir, config, case_file):
    case = json.loads(case_file.read_text(encoding="utf-8"))
    name = case.get("name") or case_file.stem
    expect = case.get("expect") or {}
    with tempfile.TemporaryDirectory() as tmp:
        project, home = Path(tmp) / "project", Path(tmp) / "home"
        project.mkdir()
        home.mkdir()
        try:
            write_files(project, case.get("files"))
            write_files(home, case.get("home_files"))
        except ValueError as e:
            return name, False, str(e)

        payload = dict(case.get("input") or {})
        payload.setdefault("cwd", str(project))
        payload.setdefault("session_id", "test-session")
        event = payload.get("hook_event_name")
        if not event:
            return name, False, "input.hook_event_name is required"

        if event not in EVENTS:
            return name, False, f"run-hook-tests doesn't model {event!r} yet: add it to EVENTS from the Claude Code hooks reference"
        field = EVENTS[event]["matcher"]
        commands = []
        groups = (config.get("hooks") or {}).get(event) or []
        if not isinstance(groups, list) or not all(isinstance(g, dict) and isinstance(g.get("hooks", []), list) for g in groups):
            return name, False, f"hooks.json: hooks.{event} must be a list of groups, each with a list of hooks"
        for group in groups:
            if field and not matches(group.get("matcher"), payload.get(field)):
                continue
            commands += [h for h in group.get("hooks", []) if isinstance(h, dict) and h.get("type") == "command"]

        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(home),
            "CLAUDE_PLUGIN_ROOT": str(ROOT),
            "CLAUDE_PROJECT_DIR": str(project),
        }
        results = []
        for cmd in commands:
            try:
                proc = subprocess.run(
                    ["/bin/sh", "-c", cmd["command"]],
                    input=json.dumps(payload),
                    capture_output=True,
                    text=True,
                    cwd=project,
                    env=env,
                    timeout=cmd.get("timeout", DEFAULT_TIMEOUT),
                )
            except subprocess.TimeoutExpired:
                results.append(("error", "timed out"))
                continue
            results.append(outcome_of(proc, event, bool(cmd.get("async"))))

    got = next((o for o in SEVERITY if any(r[0] == o for r in results)), "none")
    message = "\n".join(m for _, m in results if m)
    problems = []
    if got != expect.get("outcome"):
        problems.append(f"outcome {got!r}, expected {expect.get('outcome')!r}")
    for text in expect.get("message_contains", []):
        if text not in message:
            problems.append(f"message lacks {text!r}")
    for text in expect.get("message_excludes", []):
        if text in message:
            problems.append(f"message contains {text!r}")
    detail = "; ".join(problems)
    if problems and message:
        detail += f"\n      message: {message[:400]}"
    return name, not problems, detail


def run_unittests(hook_dir):
    """Run the hook's test_*.py files. Returns (ok, detail)."""
    # Runs from a temporary folder with a clean environment, like the JSON
    # cases, so neither relative paths nor variables such as CLAUDE_CONFIG_DIR
    # can reach the real setup. The hook folder is on PYTHONPATH so tests can
    # import its scripts, and tests/ needs no __init__.py.
    with tempfile.TemporaryDirectory() as tmp:
        home, work = Path(tmp) / "home", Path(tmp) / "work"
        home.mkdir()
        work.mkdir()
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(home),
            "TMPDIR": tmp,
            "CLAUDE_PLUGIN_ROOT": str(ROOT),
            "PYTHONPATH": str(hook_dir),
        }
        for key in ("LANG", "LC_ALL"):
            if key in os.environ:
                env[key] = os.environ[key]
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", str(hook_dir / "tests"), "-p", "test_*.py"],
            cwd=work,
            env=env,
            capture_output=True,
            text=True,
        )
    detail = (proc.stderr or proc.stdout).strip()
    # Python before 3.12 exits 0 when discovery finds no tests, which would
    # count an empty or misnamed test file as coverage.
    ran = re.search(r"^Ran (\d+) tests?", detail, re.M)
    if proc.returncode == 0 and (not ran or int(ran.group(1)) == 0):
        return False, "unittest ran 0 tests: test methods must be named test_*\n" + detail
    return proc.returncode == 0, detail


def main(argv):
    dirs = [Path(a).resolve() for a in argv] or sorted(p for p in HOOKS_DIR.glob("*") if p.is_dir())
    if not dirs:
        print("run-hook-tests: no hooks yet")
        return 0
    failures = 0
    total = 0
    for hook_dir in dirs:
        rel = hook_dir.relative_to(ROOT) if hook_dir.is_relative_to(ROOT) else hook_dir
        try:
            config = json.loads((hook_dir / "hooks.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"FAIL {rel}: hooks.json: {e}")
            failures += 1
            continue
        if not isinstance(config, dict):
            print(f"FAIL {rel}: hooks.json must be a JSON object")
            failures += 1
            continue
        tests_dir = hook_dir / "tests"
        for case_file in sorted(tests_dir.rglob("*.json")) if tests_dir.is_dir() else []:
            total += 1
            name, ok, detail = run_case(hook_dir, config, case_file)
            if not ok:
                failures += 1
                print(f"FAIL {rel}: {name}: {detail}")
        # unittest discovery looks only at the top of tests/, so only files there count.
        if tests_dir.is_dir() and any(tests_dir.glob("test_*.py")):
            total += 1
            ok, detail = run_unittests(hook_dir)
            if not ok:
                failures += 1
                print(f"FAIL {rel}: unittest\n{detail}")
    if failures:
        print(f"run-hook-tests: {failures} of {total} failed")
        return 1
    print(f"run-hook-tests: {total} test(s) in {len(dirs)} hook(s) passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
