#!/usr/bin/env python3
"""Count violations of mechanically checkable rules in Claude Code transcripts, per model.

Why this exists: the audit session has the file loaded, so it can show a rule losing but never
a rule no longer being needed. Past transcripts are free evidence of whether a rule is losing
today, on which model. They are observational (every mined session had the rule loaded), so a
count can support a sharpen or move card, or veto a delete. It never admits a delete.

Local and read-only. It reads only the current user's own Claude Code transcripts under
~/.claude/projects (plus an optional labels or predicates file you name), writes nothing, sends
nothing over the network, and imports only the Python standard library. Hits it prints quote
transcript text, so keep its output on your machine.

    python3 mine_transcripts.py (--global | --repo PATH | --skill NAME) --since YYYY-MM-DD
                                [--rule ID ...] [--include-sidechains] [--sample 10]
                                [--labels labels.json]
    python3 mine_transcripts.py --list-rules
    python3 mine_transcripts.py --grade RULE <artifact file>     (ablation grading)
    python3 mine_transcripts.py --predicates <rules.json> ...    (run-scoped extra rules)

Built-in rules. Three common house rules ship as worked examples (no em-dash in replies, none
in authored text, no AI co-author trailer). They only matter if the audited file has such a rule;
for anything else, write a predicate file.

Run-scoped rules. The built-in rules check owner preferences, which are never ablated, so an
ablation of a non-owner rule needs its own predicate. Put it in a JSON file in the scratchpad
rather than editing this script, so the skill itself stays unchanged:

    {"no-help-offer": {"description": "reply ends by offering more help",
                       "scope": "prose", "pattern": "let me know if|happy to help",
                       "ignore_case": true, "violation_when": "present"}}

scope is "prose" (assistant text) or "authored" (commit messages, PR and issue bodies, comments).
violation_when is "present" (the pattern is the failure) or "absent" (the pattern is required).

The hand-label gate. Naive predicates match compliance as easily as violation (a session that
greps for an em-dash to remove it looks like one that wrote it). So no count reaches a report
until at least 10 sampled hits for that rule are labeled by hand. `--sample N` prints hits
with ids; put the verdicts in a JSON file, {"<hit id>": true | false} (true = real violation),
and pass it with `--labels`. Until then the rule's line says GATED.

Statuses per hit:
  violation   the predicate matched the authored text
  unresolved  the authored text lives in a file (--body-file, -F), so it cannot be seen here
  blocked     a hook or permission rule denied the call, so the rule held mechanically

`--since` should be the date the rule was added. `~/.claude` is not in git, so the owner
supplies it.

Exposure scope, required for mining. A count means something only over sessions that had the
audited file loaded, so pick the scope that matches it:
  --global       a global ~/.claude/CLAUDE.md: every session.
  --repo PATH    a project CLAUDE.md or AGENTS.md: only sessions whose transcript folder is that
                 repo's (Claude Code names it after the session's working directory) or one of
                 its `.claude/worktrees` sessions. Sessions started in a subdirectory, and nested
                 instruction files, are not covered.
  --skill NAME   a SKILL.md: only sessions where that skill was invoked (a Skill tool call or a
                 /NAME command), counted from the invocation onward.
When no session matches, the script says so: leave transcript evidence off the card and put
"transcripts: exposure not established" under Not checked.
"""
import argparse
import collections
import datetime as dt
import glob
import hashlib
import json
import os
import re
import sys

ROOT = os.path.expanduser("~/.claude/projects")
EMDASH = "\u2014"
GATE = 10

AUTHORING_CMD = re.compile(r"\bgit\s+commit\b|\bgh\s+(pr|issue)\s+(create|edit|comment)\b|\bgh\s+api\b[^|;&]*comments")
# Authored text starts at the first message-bearing flag or heredoc. Taking only what follows
# keeps a grep or sed earlier in the same command from counting as authored prose.
AUTHOR_START = re.compile(r"(?:^|\s)(?:-[A-Za-z]*m|--message|--body|-b|--title|-t)[\s=]"
                          r"|(?:^|\s)-f\s+body=|<<-?\s*['\"]?\w+")
# A body read from a file, or expanded from a command or variable at run time, is not visible
# in the transcript, so it can be neither a violation nor compliance. A $(cat <<EOF) heredoc
# is the exception: its text is right there in the command.
FILE_BODY = re.compile(r"(?:^|\s)(?:--body-file|-F|--file)\s|(?:--body|-b|-m|--message)[\s=]+[\"']?\$(?!\(cat\s*<<)")


def authored(cmd):
    m = AUTHOR_START.search(cmd)
    return cmd[m.start():] if m else ""


def r_emdash_prose(kind, text):
    if kind != "text":
        return None
    return "violation" if EMDASH in text else "ok"


def r_emdash_authored(kind, text):
    if kind != "bash" or not AUTHORING_CMD.search(text):
        return None
    body = authored(text)
    if EMDASH in body:
        return "violation"
    return "unresolved" if FILE_BODY.search(text) else "ok"


def r_ai_attribution(kind, text):
    if kind != "bash" or not re.search(r"\bgit\s+commit\b|\bgh\s+pr\s+(create|edit)\b", text):
        return None
    body = authored(text)
    if re.search(r"Co-Authored-By:\s*Claude|Generated with \[?Claude Code", body, re.I):
        return "violation"
    return "unresolved" if FILE_BODY.search(text) else "ok"


RULES = {
    "emdash-prose": (r_emdash_prose, "em-dash in assistant prose"),
    "emdash-authored": (r_emdash_authored, "em-dash in a commit message, PR or issue body, or comment"),
    "ai-attribution": (r_ai_attribution, "Claude co-author trailer or 'Generated with Claude Code' line"),
}

# The same rules, judged on a finished artifact (a reply, a commit message, a PR body) rather
# than a transcript, so an ablation probe is graded by the predicate the miner uses.
ARTIFACT = {
    "emdash-prose": lambda s: EMDASH in s,
    "emdash-authored": lambda s: EMDASH in s,
    "ai-attribution": lambda s: bool(re.search(r"Co-Authored-By:\s*Claude|Generated with \[?Claude Code", s, re.I)),
}


def load_predicates(path):
    with open(path, encoding="utf-8") as fh:
        spec = json.load(fh)
    for rid, r in spec.items():
        if rid in RULES:
            raise ValueError(f"{rid} would shadow a built-in rule")
        if r["scope"] not in ("prose", "authored") or r["violation_when"] not in ("present", "absent"):
            raise ValueError(f"{rid}: scope must be prose or authored, violation_when present or absent")
        rx = re.compile(r["pattern"], re.I if r.get("ignore_case") else 0)
        bad = (lambda s, rx=rx: bool(rx.search(s))) if r["violation_when"] == "present" \
            else (lambda s, rx=rx: not rx.search(s))

        def transcript(kind, text, bad=bad, scope=r["scope"]):
            if scope == "prose":
                return None if kind != "text" else ("violation" if bad(text) else "ok")
            if kind != "bash" or not AUTHORING_CMD.search(text):
                return None
            body = authored(text)
            if body and bad(body):
                return "violation"
            return "unresolved" if FILE_BODY.search(text) else "ok"

        RULES[rid] = (transcript, r.get("description", rid))
        ARTIFACT[rid] = bad


def parse_ts(s):
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


def tool_result_denied(block):
    if not block.get("is_error"):
        return False
    content = block.get("content")
    if isinstance(content, list):
        content = " ".join(c.get("text", "") for c in content if isinstance(c, dict))
    # Only a refusal from Claude Code itself means the rule held mechanically. git's own
    # "pre-commit hook failed" or ssh's "Permission denied (publickey)" are the command failing
    # after it ran, so they stay violations.
    return bool(re.search(r"PreToolUse|hook (?:blocked|denied)|blocked by (?:a )?hook|"
                          r"permission (?:rule|to use)|denied by (?:your )?(?:permission|settings)|"
                          r"user (?:rejected|denied|doesn't want)",
                          str(content or ""), re.I))


def repo_folder(path):
    """Claude Code's transcript folder name for a working directory: every character that is
    not a letter or digit becomes '-'."""
    return re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(os.path.expanduser(path)))


def in_scope(path, args):
    if not args.repo:
        return True
    folder = os.path.relpath(path, ROOT).split(os.sep)[0]
    want = repo_folder(args.repo)
    return folder == want or folder.startswith(want + "--claude-worktrees-")


def invokes_skill(d, name):
    """True when this transcript line shows the skill being invoked."""
    msg = d.get("message") or {}
    content = msg.get("content")
    if d.get("type") == "assistant" and isinstance(content, list):
        for b in content:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Skill":
                skill = str((b.get("input") or {}).get("skill", ""))
                if skill == name or skill.endswith(":" + name):
                    return True
    if d.get("type") == "user":
        text = content if isinstance(content, str) else " ".join(
            b.get("text", "") for b in (content or []) if isinstance(b, dict))
        if re.search(r"<command-name>/?(?:[\w-]+:)?" + re.escape(name) + r"</command-name>", text):
            return True
    return False


def mine(args, rules):
    since = dt.datetime.fromisoformat(args.since).replace(tzinfo=dt.timezone.utc)
    cutoff = since.timestamp()
    files = [f for f in glob.glob(ROOT + "/**/*.jsonl", recursive=True)
             if os.path.getmtime(f) >= cutoff and in_scope(f, args)]
    exposed = set()
    counts = collections.defaultdict(collections.Counter)
    hits = collections.defaultdict(list)
    for path in files:
        pending = {}
        live = not args.skill
        with open(path, encoding="utf-8", errors="replace") as fh:
            for lineno, line in enumerate(fh, 1):
                if ('"assistant"' not in line and '"tool_result"' not in line
                        and not (args.skill and "command-name" in line)):
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if not live and invokes_skill(d, args.skill):
                    live = True
                if not live:
                    continue
                exposed.add(path)
                ts = parse_ts(d.get("timestamp"))
                if ts is not None and ts < since:
                    continue
                msg = d.get("message") or {}
                content = msg.get("content")
                if not isinstance(content, list):
                    continue
                if d.get("type") == "user":
                    for b in content:
                        if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in pending:
                            for hit in pending.pop(b["tool_use_id"]):
                                if tool_result_denied(b):
                                    counts[(hit["rule"], hit["model"])][hit["status"]] -= 1
                                    hit["status"] = "blocked"
                                    counts[(hit["rule"], hit["model"])]["blocked"] += 1
                    continue
                if d.get("type") != "assistant":
                    continue
                if d.get("isSidechain") and not args.include_sidechains:
                    continue
                model = msg.get("model") or "?"
                if model == "<synthetic>":
                    continue
                for bi, b in enumerate(content):
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "text":
                        kind, text = "text", b.get("text", "")
                    elif b.get("type") == "tool_use" and b.get("name") == "Bash":
                        kind, text = "bash", (b.get("input") or {}).get("command", "")
                    else:
                        continue
                    for rid in rules:
                        status = RULES[rid][0](kind, text)
                        if status is None:
                            continue
                        counts[(rid, model)]["opportunities"] += 1
                        if status == "ok":
                            continue
                        counts[(rid, model)][status] += 1
                        hid = hashlib.sha1(f"{path}:{lineno}:{bi}:{rid}".encode()).hexdigest()[:10]
                        hit = {"id": hid, "rule": rid, "model": model, "status": status,
                               "where": f"{os.path.relpath(path, ROOT)}:{lineno}", "text": text}
                        hits[rid].append(hit)
                        if kind == "bash" and b.get("id"):
                            pending.setdefault(b["id"], []).append(hit)
    return len(exposed), counts, hits


def snippet(text, width=160):
    i = text.find(EMDASH)
    i = i if i >= 0 else 0
    s = text[max(0, i - width // 2): i + width // 2]
    return " ".join(s.split())


def main():
    ap = argparse.ArgumentParser(description="Per-model rule-violation counts from Claude Code transcripts (read-only).")
    ap.add_argument("--since", help="YYYY-MM-DD, normally the date the rule was added")
    ap.add_argument("--days", type=float, help="alternative to --since")
    ap.add_argument("--rule", action="append", help="repeatable; default all")
    ap.add_argument("--predicates", help="JSON file of run-scoped rules (see the module docstring)")
    scope = ap.add_mutually_exclusive_group()
    scope.add_argument("--global", dest="global_", action="store_true",
                       help="audited file is the global ~/.claude/CLAUDE.md: every session")
    scope.add_argument("--repo", help="audited file is this repo's CLAUDE.md or AGENTS.md")
    scope.add_argument("--skill", help="audited file is this skill's SKILL.md")
    ap.add_argument("--include-sidechains", action="store_true",
                    help="subagent turns often run without the user's CLAUDE.md, so they are off by default")
    ap.add_argument("--sample", type=int, default=0, help="print up to N violation hits per rule for labeling")
    ap.add_argument("--labels", help='JSON {"<hit id>": true|false}, true meaning a real violation')
    ap.add_argument("--list-rules", action="store_true")
    ap.add_argument("--grade", nargs=2, metavar=("RULE", "FILE"),
                    help="judge one artifact file; prints violation or ok, exit 1 on violation")
    args = ap.parse_args()
    if args.predicates:
        try:
            load_predicates(args.predicates)
        except (OSError, ValueError, KeyError, re.error) as e:
            ap.error(f"--predicates: {e}")
    unknown = sorted(set(args.rule or []) - set(RULES))
    if unknown:
        ap.error(f"unknown rule(s) {unknown}; known: {sorted(RULES)}")

    if args.grade:
        rid, path = args.grade
        if rid not in ARTIFACT:
            ap.error(f"unknown rule {rid}")
        with open(path, encoding="utf-8", errors="replace") as fh:
            bad = ARTIFACT[rid](fh.read())
        print("violation" if bad else "ok")
        return 1 if bad else 0
    if args.list_rules:
        for rid, (_, desc) in RULES.items():
            print(f"{rid:16s} {desc}")
        return 0
    if not (args.global_ or args.repo or args.skill):
        ap.error("mining needs an exposure scope: --global, --repo PATH or --skill NAME "
                 "(see the module docstring)")
    if not args.since and args.days is None:
        ap.error("give --since YYYY-MM-DD (the rule's add date) or --days N")
    if not args.since:
        args.since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=args.days)).date().isoformat()
    labels = {}
    if args.labels:
        with open(args.labels, encoding="utf-8") as fh:
            labels = json.load(fh)
    rules = args.rule or list(RULES)

    nfiles, counts, hits = mine(args, rules)
    where = ("all sessions" if args.global_ else
             f"repo folder {repo_folder(args.repo)}" if args.repo else f"sessions invoking {args.skill}")
    print(f"exposed transcripts since {args.since} ({where}): {nfiles}"
          f"{'' if args.include_sidechains else ' (sidechains excluded)'}")
    if not nfiles:
        print("no session shows exposure to the audited file: omit transcript evidence and list "
              "'transcripts: exposure not established' under Not checked")
        return 0
    for rid in rules:
        viol = [h for h in hits[rid] if h["status"] == "violation"]
        labeled = [h for h in viol if h["id"] in labels]
        real = sum(1 for h in labeled if labels[h["id"]])
        # A rule that mostly holds may never reach 10 hits; labeling every hit it has is enough.
        need = min(GATE, len(viol))
        if not viol:
            gate = "no violation hits, nothing to label"
        elif len(labeled) >= need:
            gate = f"validated: {real}/{len(labeled)} labeled hits are real violations"
        else:
            gate = f"GATED: {len(labeled)}/{need} hits labeled; do not put these counts on a card"
        print(f"\n{rid}: {RULES[rid][1]}\n  {gate}")
        print(f"  {'model':32s} {'opps':>7s} {'viol':>6s} {'unres':>6s} {'blocked':>7s}")
        for (r, model), c in sorted(counts.items()):
            if r == rid:
                print(f"  {model:32s} {c['opportunities']:7d} {c['violation']:6d} "
                      f"{c['unresolved']:6d} {c['blocked']:7d}")
        if args.sample:
            viol = [h for h in hits[rid] if h["status"] == "violation"]
            step = max(1, len(viol) // args.sample) if viol else 1
            for h in viol[::step][:args.sample]:
                mark = "" if h["id"] not in labels else f" [labeled {labels[h['id']]}]"
                print(f"    {h['id']} {h['model']} {h['where']}{mark}\n      {snippet(h['text'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
