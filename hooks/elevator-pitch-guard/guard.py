#!/usr/bin/env python3
"""Blocks `gh pr create` when the repo asks for an elevator pitch and the body has none.

A repo opts in by putting an `**Elevator pitch**` line in its pull request
template. In a repo whose template doesn't ask for one, this hook does nothing,
so installing it never blocks pull requests in repos that don't use the
convention.

The command is parsed as shell, so only a real `gh pr create` counts: text that
merely mentions it (an echo, a file being written) is ignored. Only a body the
hook can read is checked: --body/-b with literal text or a heredoc, --body
"$(cat file)", and --body-file/-F. Anything it can't read or doesn't expect
lets the command through: no body, a body built from a variable or other shell
expansion, --body-file -, a missing file, a target repository other than the
local one (--repo or GH_REPO), unparseable quoting, or bad input.
"""
import json
import os
import re
import shlex
import sys

PITCH = re.compile(r"\*\*Elevator pitch\*\*", re.IGNORECASE)
SEPARATORS = set("();|&\n")
REDIRECTS = set("<>")
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
# gh pr create flags that take a separate value, other than the ones parsed below.
VALUE_FLAGS = {"--title", "-t", "--base", "-B", "--head", "-H", "--label", "-l", "--assignee", "-a",
               "--reviewer", "-r", "--milestone", "-m", "--project", "-p", "--template", "-T", "--recover"}
# --body "$(cat file)" and --body "$(cat <<'EOF' ... EOF)", after shell quoting is removed.
CAT_FILE = re.compile(r"^\$\(\s*cat\s+(?P<path>[^\s<>()]+)\s*\)$")
CAT_HEREDOC = re.compile(r"^\$\(\s*cat\s*<<-?\s*(?P<q>['\"]?)(?P<tag>\w+)(?P=q)[^\n]*\n(?P<body>.*?)\n\s*(?P=tag)\s*\)\s*$", re.DOTALL)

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


MAX_READ = 1_000_000


def read(path, base):
    """A regular file's text, or None. Pipes, devices such as /dev/stdin and
    oversized files count as unreadable, so the hook never stalls on them."""
    full = os.path.expanduser(path)
    if not os.path.isabs(full):
        full = os.path.join(base, full)
    try:
        if not os.path.isfile(full) or os.path.getsize(full) > MAX_READ:
            return None
        with open(full, encoding="utf-8", errors="replace") as f:
            return f.read(MAX_READ)
    except OSError:
        return None


GITHUB_REMOTE = re.compile(r"github\.com[:/](?P<nwo>[^/\s]+/[^/\s]+?)(?:\.git)?/?$")


def local_repos(root):
    """owner/name for each GitHub remote in the repo's .git/config."""
    text = read(os.path.join(root, ".git", "config"), root) or ""
    names = set()
    for line in text.splitlines():
        key, _, value = line.strip().partition("=")
        if key.strip() == "url":
            m = GITHUB_REMOTE.search(value.strip())
            if m:
                names.add(m.group("nwo").lower())
    return names


def tokens(command):
    """Shell words, with each run of ( ) ; | & newline as its own token.
    Raises ValueError on quoting it can't parse."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars="();<>|&\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    return list(lexer)


KEYWORDS = {"then", "do", "else", "elif", "!", "{", "time", "command", "exec"}


def simple_commands(words):
    """Split tokens into simple commands. Yields (words, files it redirects output
    to). Heredoc contents are skipped: they're data, not commands."""
    current, written, i = [], [], 0
    while i < len(words):
        w = words[i]
        if w and set(w) <= SEPARATORS:
            if current or written:
                yield current, written
            current, written = [], []
        elif w and set(w) <= REDIRECTS:
            target = words[i + 1] if i + 1 < len(words) else None
            if w == "<<<":
                i += 1  # a here-string: one word of input, not a heredoc
            elif w.startswith("<<"):
                # Skip to the line that closes the heredoc.
                tag = (target or "").lstrip("-")
                i += 2
                while i < len(words) and not (words[i] == tag and words[i - 1] == "\n"):
                    i += 1
            elif ">" in w and target is not None:
                written.append(target)
                i += 1
            else:
                i += 1
        else:
            current.append(w)
        i += 1
    if current or written:
        yield current, written


def flag_value(args, i, long, short):
    """(value, next index) when args[i] is the flag in any of its spellings, else (None, i)."""
    a = args[i]
    if a in (long, short):
        return (args[i + 1] if i + 1 < len(args) else None), i + 2
    if a.startswith(long + "="):
        return a[len(long) + 1 :], i + 1
    if a.startswith(short) and len(a) > len(short) and not a.startswith("--"):
        return a[len(short) :], i + 1
    return None, i


def pr_creates(command, cwd):
    """Each real `gh pr create` in the command, as (folder it runs in, parsed flags).
    The folder is None after a `cd` the hook can't resolve."""
    here, written = cwd, set()
    for cmd, outputs in simple_commands(tokens(command)):
        if here is not None:
            written.update(os.path.normpath(os.path.join(here, p)) for p in outputs)
        env = {}
        while cmd and (ASSIGNMENT.match(cmd[0]) or cmd[0] in KEYWORDS):
            name, _, value = cmd.pop(0).partition("=")
            env[name] = value
        if not cmd:
            continue
        if cmd[0] in ("cd", "pushd") and len(cmd) > 1:
            target = os.path.expanduser(cmd[1])
            if "$" in target or "`" in target:
                here = None  # a folder only the shell knows
            elif here is not None:
                here = target if os.path.isabs(target) else os.path.normpath(os.path.join(here, target))
            continue
        if here is not None and cmd[0] in ("tee", "cp", "mv") and len(cmd) > 1:
            # Files these write: tee's arguments, cp and mv's destination.
            dests = [a for a in cmd[1:] if not a.startswith("-")] if cmd[0] == "tee" else cmd[-1:]
            written.update(os.path.normpath(os.path.join(here, d)) for d in dests)
        if cmd[:3] != ["gh", "pr", "create"]:
            continue
        flags = {"repo": env.get("GH_REPO"), "written": set(written)}
        args, i = cmd[3:], 0
        while i < len(args):
            # Other flags' values (a title starting with "-b", say) are never body flags.
            if args[i] in VALUE_FLAGS:
                i += 2
                continue
            for key, long, short in (("body", "--body", "-b"), ("body_file", "--body-file", "-F"), ("repo", "--repo", "-R")):
                value, j = flag_value(args, i, long, short)
                if j != i:
                    flags[key] = value
                    i = j
                    break
            else:
                i += 1
        yield here, flags


def body_text(flags, base):
    """The PR body as far as it can be read, or None when there is none or it's unreadable."""
    if "body_file" in flags:
        path = flags["body_file"]
        if path in (None, "-"):
            return None
        # Written earlier in the same command: the file on disk is the old text.
        if os.path.normpath(os.path.join(base, os.path.expanduser(path))) in flags["written"]:
            return None
        return read(path, base)
    body = flags.get("body")
    if body is None:
        return None
    heredoc = CAT_HEREDOC.match(body)
    if heredoc:
        return heredoc.group("body")
    cat = CAT_FILE.match(body)
    if cat:
        return read(cat.group("path").strip("'\""), base)
    # A variable or other expansion: the real text only exists once the shell runs.
    if "$" in body or "`" in body:
        return None
    return body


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


def missing_pitch(command, cwd):
    if "gh" not in command:
        return False
    try:
        creates = list(pr_creates(command, cwd))
    except ValueError:
        return False  # quoting it can't parse
    for here, flags in creates:
        if here is None:
            continue
        root = repo_root(here)
        # A PR for another repository: its template isn't on disk here, so
        # there's nothing to check against. One naming this repo is checked.
        target = flags.get("repo") or os.environ.get("GH_REPO")
        if target is not None:
            # OWNER/REPO, HOST/OWNER/REPO or a URL: compare the last two parts.
            nwo = "/".join(target.strip().rstrip("/").removesuffix(".git").split("/")[-2:]).lower()
            if nwo not in local_repos(root):
                continue
        if not asks_for_pitch(root):
            continue
        body = body_text(flags, here)
        if body is not None and not PITCH.search(body):
            return True
    return False


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    if not isinstance(data, dict) or data.get("tool_name") != "Bash":
        return
    tool_input = data.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str):
        return
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else os.getcwd()
    if not missing_pitch(command, cwd):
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
