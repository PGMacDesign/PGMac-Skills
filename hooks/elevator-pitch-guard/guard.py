#!/usr/bin/env python3
"""Reminds Claude to put an elevator pitch in every pull request, or blocks until it does.

Runs before each Bash command. When the command opens a pull request with
`gh pr create` and the body it can read has no `**Elevator pitch**` line, it
acts according to PGMAC_ELEVATOR_PITCH, set in Claude Code's settings:

  optional (default)  lets the PR through and tells Claude to add the line
  required            blocks the command until the body has the line
  off                 does nothing

This is a best-effort reminder. It reads the command as shell, so only a real
`gh pr create` counts, and it checks only a body it can be sure of: literal
--body text, a heredoc with nothing for the shell to expand, --body
"$(cat file)", or --body-file. Anything
else lets the command through untouched: no body, a body built from a variable
or other shell expansion, a body file written earlier in the same command or
reached through a `cd`, --body-file -, an unreadable file, quoting it can't
parse, or anything unexpected.
"""
import json
import os
import re
import shlex
import sys

MODE_VAR = "PGMAC_ELEVATOR_PITCH"
MODES = ("optional", "required", "off")
DEFAULT_MODE = "optional"

PITCH = re.compile(r"\*\*Elevator pitch\*\*", re.IGNORECASE)
HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
SEPARATORS = set("();|&\n")
REDIRECTS = set("<>")
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
KEYWORDS = {"then", "do", "else", "elif", "!", "{", "time", "command", "exec"}
MOVES = {"cd", "pushd", "popd"}
# gh pr create flags that take a separate value, other than the body flags parsed below.
VALUE_FLAGS = {"--title", "-t", "--base", "-B", "--head", "-H", "--label", "-l", "--assignee", "-a",
               "--reviewer", "-r", "--milestone", "-m", "--project", "-p", "--template", "-T",
               "--recover", "--repo", "-R"}
# --body "$(cat file)", after shell quoting is removed.
CAT_FILE = re.compile(r"^\$\(\s*cat\s+(?P<path>[^\s<>()$`]+)\s*\)$")
HEREDOC_START = re.compile(r"<<(?P<dash>-?)[ \t]*(?P<q>['\"]?)(?P<tag>[A-Za-z_]\w*)(?P=q)")
PR_CREATE = re.compile(r"\bgh\s+pr\s+create\b")
MAX_READ = 1_000_000

SKILL_URL = "https://github.com/PGMacDesign/PGMac-Skills/tree/main/skills/engineering/feature-elevator-pitch"
EXAMPLE = (
    "`> **Elevator pitch** Going back a step in checkout used to wipe the address you'd typed. "
    "The form now keeps it as you move between steps.`"
)
SKILL_NOTE = (
    "The feature-elevator-pitch skill writes this line. If that skill isn't available, tell the user "
    f"it pairs with this hook and can be installed from {SKILL_URL} "
    "(in Claude Code: /plugin install pgmac-engineering@pgmac-skills)."
)
BLOCK = (
    "This pull request body has no `> **Elevator pitch**` line. Add one to three sentences saying who "
    f"benefits from the change and how, as its own blockquote paragraph near the top (for example: {EXAMPLE}), "
    f"then run the same command again. {SKILL_NOTE} The user can make this a reminder instead of a block "
    f"by setting {MODE_VAR}=optional in their Claude Code settings."
)
NUDGE = (
    "This pull request is being opened without a `> **Elevator pitch**` line. Once it's created, add one "
    "to three sentences saying who benefits from the change and how, as its own blockquote paragraph near "
    f"the top of the description (for example: {EXAMPLE}). Fetch the live description with "
    "`gh pr view <pr> --json body -q .body` right before editing, add only that line, and write the whole "
    f"description back with `gh pr edit <pr> --body-file <file>`. {SKILL_NOTE}"
)


def mode():
    value = os.environ.get(MODE_VAR, "").strip().lower()
    return value if value in MODES else DEFAULT_MODE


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


def lift_heredocs(command):
    """Take heredoc bodies out of the command before shell parsing.

    Quotes and apostrophes in a heredoc body are plain text, but shlex doesn't
    know that, so a body like `Renames the "Save" button` would split the
    command apart. A `--body "$(cat <<TAG ... TAG)"` becomes a placeholder word
    whose text is kept in the returned dict, with whether its tag was quoted;
    any other heredoc's body is dropped from the command, keeping the rest of
    its first line (where a redirect such as `> pr.md` may sit), and returned
    in the dropped list. A heredoc with no closing line is left alone."""
    stash, dropped, out, pos = {}, [], [], 0
    while True:
        m = HEREDOC_START.search(command, pos)
        if not m:
            break
        eol = command.find("\n", m.end())
        if eol == -1:
            break
        tag = re.escape(m.group("tag"))
        close = re.compile(r"^[ \t]*" + tag + r"[ \t]*$", re.MULTILINE).search(command, eol + 1)
        if not close:
            break
        body = command[eol + 1 : close.start()]
        body = body[:-1] if body.endswith("\n") else body
        rest = command[m.end() : eol]
        prefix = command[pos : m.start()]
        opening = re.search(r'"\$\(\s*cat\s*$', prefix)
        closing = re.match(r'\s*\)"', command[close.end() :])
        if opening and closing and not rest.strip():
            key = f"PITCHGUARDHEREDOC{len(stash)}"
            stash[key] = (bool(m.group("q")), body)
            out.append(prefix[: opening.start()] + key)
            pos = close.end() + closing.end()
        else:
            out.append(prefix + rest)
            dropped.append(body)
            pos = close.end()
    out.append(command[pos:])
    return "".join(out), stash, dropped


def tokens(command):
    """Shell words, with each run of ( ) ; | & newline as its own token.
    Raises ValueError on quoting it can't parse."""
    # A backslash at the end of a line continues the command on the next one.
    lexer = shlex.shlex(command.replace("\\\n", " "), posix=True, punctuation_chars="();<>|&\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    return list(lexer)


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


def pr_creates(command):
    """Each real `gh pr create` in the command, as its parsed body flags."""
    written, moved = set(), False
    for cmd, outputs in simple_commands(tokens(command)):
        written.update(outputs)
        while cmd and (ASSIGNMENT.match(cmd[0]) or cmd[0] in KEYWORDS):
            cmd.pop(0)
        if not cmd:
            continue
        if cmd[0] in MOVES:
            moved = True
            continue
        if cmd[0] in ("tee", "cp", "mv") and len(cmd) > 1:
            # Files these write: tee's arguments, cp and mv's destination.
            written.update([a for a in cmd[1:] if not a.startswith("-")] if cmd[0] == "tee" else cmd[-1:])
        if cmd[:3] != ["gh", "pr", "create"]:
            continue
        flags = {"written": set(written), "moved": moved}
        args, i = cmd[3:], 0
        while i < len(args):
            # Other flags' values (a title starting with "-b", say) are never body flags.
            if args[i] in VALUE_FLAGS:
                i += 2
                continue
            for key, long, short in (("body", "--body", "-b"), ("body_file", "--body-file", "-F")):
                value, j = flag_value(args, i, long, short)
                if j != i:
                    flags[key] = value
                    i = j
                    break
            else:
                i += 1
        yield flags


def file_text(path, flags, base):
    """A body file's text, or None when the hook can't be sure what gh will read."""
    if path in (None, "-") or path in flags["written"]:
        return None  # stdin, or written earlier in this command: the file on disk is old text
    # Named earlier in the command (sed -i, a script, ./pr.md for pr.md): it may
    # be rewritten before gh reads it, so the file on disk could be old text.
    name = os.path.basename(path)
    if name and name in flags["prior"]:
        return None
    if flags["moved"] and not os.path.isabs(os.path.expanduser(path)):
        return None  # relative to a folder the command changed into
    return read(path, base)


def body_text(flags, command, stash, base):
    """The PR body as far as it can be read, or None when there is none or it's unreadable."""
    if "body_file" in flags:
        return file_text(flags["body_file"], flags, base)
    body = flags.get("body")
    if body is None:
        return None
    if body in stash:
        quoted, text = stash[body]
        # An unquoted heredoc expands variables when it runs, so only a quoted one is literal.
        if not quoted and ("$" in text or "`" in text):
            return None
        return text
    if any(key in body for key in stash):
        return None  # a heredoc joined to other text: not a body it can read whole
    cat = CAT_FILE.match(body)
    if cat:
        return file_text(cat.group("path").strip("'\""), flags, base)
    # Single quotes keep $ and backticks literal, as in Markdown code spans.
    if ("$" in body or "`" in body) and f"'{body}'" not in command:
        return None  # a variable or other expansion: the real text only exists once the shell runs
    return body


def has_pitch(text):
    return PITCH.search(HTML_COMMENT.sub("", text)) is not None


def missing_pitch(command, cwd):
    if "gh" not in command:
        return False
    lifted, stash, dropped = lift_heredocs(command)
    starts = [m.start() for m in PR_CREATE.finditer(lifted)]
    if not starts:
        return False
    try:
        creates = list(pr_creates(lifted))
    except ValueError:
        return False  # quoting it can't parse
    for flags in creates:
        # Everything that may run before gh reads the file: the command up to
        # the last create, plus heredoc text (a script fed to python3, say).
        flags["prior"] = "\n".join([lifted[: starts[-1]], *dropped, *(text for _, text in stash.values())])
        body = body_text(flags, lifted, stash, cwd)
        if body is not None and not has_pitch(body):
            return True
    return False


def main():
    current = mode()
    if current == "off":
        return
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
    if current == "required":
        out = {"permissionDecision": "deny", "permissionDecisionReason": BLOCK}
    else:
        out = {"additionalContext": NUDGE}
    json.dump({"hookSpecificOutput": {"hookEventName": "PreToolUse", **out}}, sys.stdout)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
