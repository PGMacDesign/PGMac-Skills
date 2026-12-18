# Compact handoff

A Claude Code hook plugin that makes auto-compaction lose less. Before auto-compaction runs, Claude writes a handoff document while it still has the whole conversation in view. Right after compaction, the hook loads that document back in, next to the normal summary.

It's best-effort by design: every failure falls back to a plain compaction, so the worst case is what Claude Code does without it.

## Setup

It works with no setup. The gate follows your auto-compact window the way Claude Code does: whatever you set with `/autocompact` for a model, or `autoCompactWindow` in your settings, and otherwise Claude Code's default for the model (400K on models with a native 1M context, 200K on older ones).

The plugin includes a `compact-handoff` skill that checks this and offers the optional pieces, each asked, never forced: turning off idle compaction, a short "Compact instructions" section for your CLAUDE.md, and a git exclude for handoff files. Ask Claude to "set up compact-handoff".

Every session is gated, including headless `claude -p` and SDK runs: a long automation that crosses its window is asked for a handoff mid-turn too. In a headless run the end-of-turn ask never blocks, because the reply written after the handoff would replace the run's result; if the handoff isn't written mid-turn, that compaction runs plain.

## How it works

1. **Gate (`PreCompact`, automatic compactions only).** The first time auto-compaction fires, the gate blocks it and records a request: the handoff path (`.claude-handoff-<session>.md` in the session's working folder), the request time and the context size. Later compactions pass only once that file is valid: it exists, holds at least 500 bytes, and was written after the request.
2. **Ask (`PostToolUse` and `Stop`).** While a request is pending, Claude is told to write the handoff to that path with one Write call. `PostToolUse` delivers the ask once, mid-turn; `Stop` refuses to end the turn once while the file is missing. The ask carries the handoff content rules from Matt Pocock's [`handoff` skill](https://github.com/mattpocock/skills/blob/main/skills/productivity/handoff/SKILL.md), copied as written under its MIT license (see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)). They're inlined rather than invoked because that skill can't be called by the model and may not be installed.
3. **Compact.** The gate sees a valid file and lets compaction through with its normal summary.
4. **Load (`SessionStart` after a compaction).** The handoff is moved to the trash, then its new path and full contents are printed into the compacted context, with a note that the request is closed. If a handoff was requested but none is valid, the hook prints a recovery notice naming the transcript.

`PostToolUse` runs after every tool call, so it starts with `nudge.sh`, which checks for a pending request in shell and starts Python only when one exists.

### Where a used handoff goes

The macOS Trash, the desktop trash on Linux (when `$XDG_DATA_HOME/Trash`, by default `~/.local/share/Trash`, exists), otherwise a folder only you can read inside the OS temp folder, which is also where it goes on Windows. The archived file is readable only by you. Set `COMPACT_HANDOFF_ARCHIVE` to a folder (or several, separated like `PATH`) to choose another. If every move fails, the file stays where it is and that path is printed, so a loaded handoff is never lost.

## Fallbacks

- **The session's model can't be read** from its transcript: the floor can't be placed, so no request is opened.
- **Claude never writes the handoff**: if `Stop` fires again with the file still missing, the request is marked failed and compaction goes ahead.
- **The turn never ends** (a long autonomous run that ignores the mid-turn ask): the gate gives up and allows compaction after six blocks (about three responses), once the context grows 30,000 tokens past its size at the first block, or once it's within 20,000 tokens of the model's context limit, whichever comes first. It never opens a request that close to the limit.
- **Any exception** exits 0 with no output, which allows compaction.
- **Manual `/compact`** is never gated.
- **Subagents are never gated.** A subagent's compaction arrives with the parent's session ID and no subagent marker, so the gate identifies the main conversation another way, and every check errs toward letting compaction through without a handoff:
  - It opens a request only when the parent's own context is at the main-conversation floor: the lower of 78% of the window and the window minus 45,000 tokens (55K on a 100K window, 155K on 200K, 312K on 400K, 468K on 600K). Claude Code checks for compaction once the next request would pass the lower of about 82% of the window, where it starts preparing the summary early, and the window minus about 33,000 tokens. If that first check is let through, the early summary is applied later with no further check, so the floor sits just below it.
  - It never opens one while any subagent is active (its transcript written in the last 2 minutes), because at that floor a subagent's compaction can arrive with the parent's context just as large.
  - While a request exists, any compaction that arrives while a subagent is active is let through without releasing or using up the handoff, since it can't be told apart from a subagent's. With no subagent active, it's the main conversation's, even when Claude Code runs the check twice between two of its responses.
  - `Stop` and `PostToolUse` cancel a pending request when the parent is below the floor.

## Requirements

- **Claude Code 2.1.105 or later** for the gate to hold compaction. On older versions compaction runs right away with its normal summary, followed by a notice that no handoff was written.
- **`python3` on your PATH.** If it's missing, the hooks can't run, and Claude Code compacts as usual.
- **On Windows, Git Bash**, which Claude Code uses to run hook commands. Without it, the commands run in PowerShell and fail, which should leave compaction plain (untested on Windows).
- **`idleCompaction: false`**, which the setup skill offers, needs Claude Code 2.1.290 or later. Idle compaction summarizes a quiet session with no turn running, so no handoff can be written for it; at or above the floor, the gate holds it and asks on the next turn instead.

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `COMPACT_HANDOFF_HOME` | `~/.claude/compact-handoff` (under `CLAUDE_CONFIG_DIR` when set) | State, pending markers and `log.jsonl` |
| `COMPACT_HANDOFF_ARCHIVE` | the platform trash, then the temp folder | Where a loaded handoff is moved |
| `COMPACT_HANDOFF_MIN_BYTES` | `500` | Smallest file that counts as a handoff |
| `COMPACT_HANDOFF_GIVE_UP_MARGIN` | `30000` | Tokens of growth past the first block before the gate gives up |
| `COMPACT_HANDOFF_MAIN_SLACK` | `45000` | The floor is the lower of 78% of the window and the window minus this many tokens |

The window is read fresh at every compaction: `CLAUDE_CODE_AUTO_COMPACT_WINDOW` first, then the first of the project's `.claude/settings.local.json`, `.claude/settings.json` and the user settings that sets one for the session's model. In a file, `modelSettings.<model>.autoCompactWindow` (what `/autocompact` saves) beats the top-level `autoCompactWindow`. With none of those, or `"auto"`, it's Claude Code's default for the model. As in Claude Code, a bare number from 100 to 1000 means thousands, and the window is capped at the model's context (200K on Opus before 4.7, Sonnet before 5 and Haiku before 5.5, unless run with extended context). `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` scales the result.

`log.jsonl` records every gate, ask and load decision. Check it first when something looks off, or ask Claude to "diagnose compact-handoff".

## Why the summary isn't replaced

A hook can't change or replace the compaction summary: `PreCompact` can only allow or block. So after compaction the context holds the normal summary, the handoff document, and the current turn, which compaction keeps as is. The handoff is written by the working model with full context and tools, which is what the plain summary lacks.

## Known gaps

- **A stale handoff on resume.** A session that ends with a handoff written but not yet loaded, and is later resumed and compacted, loads that old handoff. The load notice states its age so Claude can weigh it against the summary.
- **Parallel tool calls** can each deliver the mid-turn ask once. Harmless, just repeated text.
- **Windows set outside the settings files aren't seen.** The hook reads the environment variable and the three settings files above, not the `--autocompact` startup flag, a file passed with `--settings`, or managed settings. A window set only there is replaced by the default for the model: if it's smaller, that compaction runs plain; if it's larger, the gate may ask for a handoff during a subagent's compaction. `/autocompact` itself is always seen.
- **A running subagent can cost the main conversation its handoff.** If any subagent is active when the main conversation first nears compaction, the gate lets that compaction through with the normal summary rather than risk taking a subagent's compaction for the main one's.

## Turning it off

Disable or uninstall the `pgmac-hook-compact-handoff` plugin. If you installed `pgmac-all` or `pgmac-hooks`, uninstall that bundle first, then disable this plugin; otherwise `claude plugin update` puts it back.

The setup skill's changes are separate: `python3 scripts/setup.py remove-claude-md` (in the skill's folder) removes the CLAUDE.md section. The git exclude and `idleCompaction: false` are harmless to leave.
