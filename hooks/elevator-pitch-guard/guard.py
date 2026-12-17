#!/usr/bin/env python3
"""Blocks `gh pr create` when the repo asks for an elevator pitch and the body has none.

A repo opts in by putting an `**Elevator pitch**` line in its pull request
template. In a repo whose template doesn't ask for one, this hook does nothing,
so installing it never blocks pull requests in repos that don't use the
convention.

Only a body the hook can read is checked: --body/-b, --body-file/-F, and
--body "$(cat file)". Anything it can't read or doesn't expect (no body,
--body-file -, a missing file, --repo pointing at another repository, bad
input) lets the command through.
"""
import json
import os
import re
import sys

PITCH = re.compile(r"\*\*Elevator pitch\*\*", re.IGNORECASE)
PR_CREATE = re.compile(r"\bgh\s+pr\s+create\b")
# A flag has to start a token, or a branch name like `fix-b` would read as `-b`.
BODY_FILE = re.compile(r"(?<!\S)(?:--body-file|-F)(?:=|\s+)(?P<q>['\"]?)(?P<path>[^\s'\"]+)(?P=q)")
INLINE_BODY = re.compile(r"(?<!\S)(?:--body|-b)(?:=|\s)")
OTHER_REPO = re.compile(r"(?<!\S)(?:--repo|-R)(?:=|\s)")
# --body "$(cat file)" keeps the text in a file the command string never shows.
CAT_SUBST = re.compile(r"\$\(\s*cat\s+(?P<q>['\"]?)(?P<path>[^\s'\")<]+)(?P=q)\s*\)")
# `cd some/dir && gh pr create ...` (or pushd, or either inside parentheses)
# runs gh somewhere other than the session's folder.
CD = re.compile(r"(?:^|[;&|(]\s*)(?:cd|pushd)\s+(?P<q>['\"]?)(?P<path>[^\s'\";&|)]+)(?P=q)")

TEMPLATES = [
    ".github/pull_request_template.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "pull_request_template.md",
    "PULL_REQUEST_TEMPLATE.md",
    "docs/pull_request_template.md",
    "docs/PULL_REQUEST_TEMPLATE.md",
]
TEMPLATE_DIRS = [".github/PULL_REQUEST_TEMPLATE", "PULL_REQUEST_TEMPLATE", "docs/PULL_REQUEST_TEMPLATE"]

SKILL_URL = "https://github.com/PGMacDesign/PGMac-Skills/tree/main/skills/engineering/feature-elevator-pitch"
REASON = (
    "This repository's pull request template asks for an `> **Elevator pitch**` line, "
    "and this PR body doesn't have one. Add one to three sentences saying who benefits "
    "from the change and how, as its own blockquote paragraph near the top of the body "
    "(for example: `> **Elevator pitch** Going back a step in checkout used to wipe the "
    "address you'd typed. The form now keeps it as you move between steps.`), then run "
    "the same command again. The feature-elevator-pitch skill writes this line. If that "
    "skill isn't available, tell the user it pairs with this hook and can be installed "
    f"from {SKILL_URL} (in Claude Code: /plugin install pgmac-engineering@pgmac-skills)."
)


def read(path, base):
    full = os.path.expanduser(path)
    if not os.path.isabs(full):
        full = os.path.join(base, full)
    try:
        with open(full, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def working_dir(command, cwd):
    """The folder gh runs in: the last `cd` before `gh pr create`, if any."""
    before = command[: PR_CREATE.search(command).start()]
    here = cwd
    for m in CD.finditer(before):
        target = os.path.expanduser(m.group("path"))
        here = target if os.path.isabs(target) else os.path.normpath(os.path.join(here, target))
    return here


def repo_root(start):
    here = os.path.abspath(start)
    while True:
        if os.path.exists(os.path.join(here, ".git")):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return os.path.abspath(start)
        here = parent


def asks_for_pitch(root):
    """True when any pull request template in the repo has an Elevator pitch line."""
    files = [os.path.join(root, t) for t in TEMPLATES]
    for d in TEMPLATE_DIRS:
        full = os.path.join(root, d)
        if os.path.isdir(full):
            files += [os.path.join(full, f) for f in sorted(os.listdir(full)) if f.lower().endswith(".md")]
    for f in files:
        text = read(f, root)
        if text and PITCH.search(text):
            return True
    return False


def body_text(command, base):
    """The PR body as far as it can be read, or None when there is none or it's unreadable."""
    m = BODY_FILE.search(command)
    if m:
        return None if m.group("path") == "-" else read(m.group("path"), base)
    if not INLINE_BODY.search(command):
        return None
    # Inline and heredoc bodies are in the command string itself; add any
    # files pulled in with $(cat ...) so their text is checked too.
    text = command
    for cm in CAT_SUBST.finditer(command):
        content = read(cm.group("path"), base)
        if content is None:
            return None
        text += "\n" + content
    return text


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    if not isinstance(data, dict) or data.get("tool_name") != "Bash":
        return
    tool_input = data.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str) or not PR_CREATE.search(command):
        return
    # With --repo the PR goes to a repository whose template isn't on disk here.
    if OTHER_REPO.search(command):
        return
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else os.getcwd()
    here = working_dir(command, cwd)
    if not asks_for_pitch(repo_root(here)):
        return
    body = body_text(command, here)
    if body is None or PITCH.search(body):
        return
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": REASON,
            }
        },
        sys.stdout,
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
