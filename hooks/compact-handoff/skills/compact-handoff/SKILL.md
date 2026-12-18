---
name: compact-handoff
description: "Checks and sets up the compact-handoff hooks, which have Claude write a handoff document before auto-compaction, and diagnoses handoffs that didn't load."
when_to_use: "Use when the user has the compact-handoff hook plugin and wants it set up, checked or diagnosed: \"set up compact-handoff\", \"is the handoff hook working\", \"why didn't the handoff load after compaction\", \"were my handoffs working\", \"diagnose compact-handoff\", \"prove the hooks fire in this session\", or wants to turn it off. Also use it right after the plugin is installed, and when the user asks why auto-compaction never asks for a handoff or whether it follows their /autocompact setting. Not for writing a handoff document by hand, and not for simply changing the auto-compact window or percentage, which /autocompact answers directly."
license: MIT
metadata:
  version: "0.1.0"
  status: "beta"
  claude-app: "no"
---

# compact-handoff

The compact-handoff plugin adds four Claude Code hooks:

1. When auto-compaction fires, the gate holds it.
2. Claude writes a handoff document to `.claude-handoff-<session>.md` in the session's working folder, with the full conversation still in view.
3. Compaction runs with its normal summary.
4. The handoff is moved to the trash (or a private folder in the temp folder) and loaded into the fresh context.

Every failure falls back to a plain compaction. The plugin's README explains the design and its limits; read it when the user asks how it works or when troubleshooting.

The plugin installs the hooks. This skill only checks and sets up the pieces around them, with `scripts/setup.py` and `scripts/live_check.py` (in this skill's folder). Both use only the Python standard library, install nothing and make no network calls. Every action changes one piece, is safe to repeat, backs up `settings.json` before writing it, and refuses to touch one it can't parse.

## Set up or check

1. **Check first.** Run `python3 scripts/setup.py check` and show the user the report. It changes nothing. Each line is `ok`, `todo`, `warn` or `error`.
2. **Check the auto-compact window.** The hooks work without setting one: the gate uses Claude Code's default for the model (400K on models with a native 1M context, 200K on older ones). The gate compares the session's context with the window to tell the main conversation's compaction from a subagent's, because a subagent's compaction arrives under the parent's session ID. A window set too high skips real handoffs; too low asks for one while a subagent compacts.
   - The gate reads it the way Claude Code does: `CLAUDE_CODE_AUTO_COMPACT_WINDOW` first, then the project's `.claude/settings.local.json`, `.claude/settings.json`, then the user settings. In a file, `modelSettings.<model>.autoCompactWindow` (what `/autocompact` saves) beats the top-level `autoCompactWindow`. It's read fresh at every compaction.
   - Only a window set where the hook can't see it causes trouble: the `--autocompact` startup flag, a `--settings` file, or managed settings. If the user sets it one of those ways, recommend `/autocompact` for each model instead, or a top-level fallback with `python3 scripts/setup.py window <tokens>` (100000 to 1000000).
3. **Offer the optional pieces one at a time.** Ask before each; the user may decline any of them, and the hooks work without them.
   - `python3 scripts/setup.py idle-off` sets `"idleCompaction": false`. Idle compaction summarizes a quiet session with no turn running, so no handoff can be written for it. Claude Code 2.1.290 or later honors the key; older versions ignore it.
   - `python3 scripts/setup.py claude-md` appends a short `## Compact instructions` section to the user CLAUDE.md, telling the summarizer what to keep. It skips a file that already has a different section with that heading, and reports it as `warn`.
   - `python3 scripts/setup.py git-exclude` adds `.claude-handoff-*` to the global ignore file git already reads (the `core.excludesFile` file, or git's default `~/.config/git/ignore`) without changing any git setting, so a pending handoff never shows up in `git status`.
4. **Prove the hooks fire in this session.** Run `python3 scripts/live_check.py plant`, then any trivial tool call such as `true` in Bash. That call should come back with a `[compact-handoff] Auto-compaction is on hold...` hook message. It's the test signal, not a real request: don't write a handoff. Then run `python3 scripts/live_check.py clear` in the same turn. If the turn ends before `clear`, the Stop hook asks for a handoff. `clear` prints whether the hook fired.
5. **Report** one line per change, the live check result, and anything left as `warn`.

## When something looks wrong

Run `python3 scripts/setup.py doctor` first (`--days N` to look further back than 7). It changes nothing. It matches each handoff request in the log against the compaction markers in that session's transcripts and labels it:

- **ok**: the handoff was written and loaded.
- **missed**: the main conversation compacted without a handoff.
- **false alarm**: a subagent compacted and used up the request.
- **cancelled**: the request didn't belong to the main conversation.
- **open**: still pending.
- **abandoned**: no end event and no state record.

For detail, read `log.jsonl` in the state folder (`~/.claude/compact-handoff/`, or under `CLAUDE_CONFIG_DIR` when that's set). It records every gate, ask and load decision with the session ID. Subagents share the parent's session ID, so their entries appear under it. Common entries:

- `gate_skip_no_window`: the session's model couldn't be read from its transcript, so the compaction was left plain.
- `gate_skip_not_main`: the main conversation was below the floor (the lower of 78% of the window and the window minus 45,000 tokens). Normal for subagent compactions and idle compaction.
- `gate_skip_subagent`: a subagent was active when the main conversation neared compaction, so no handoff was requested.
- `gate_skip_subagent` while a request is pending: a compaction arrived while a subagent was active, so it was let through and kept away from the main conversation's request.
- `gate_block_first` then `stop_block`: a handoff was requested.
- `stop_give_up`, `stop_give_up_headless`, `gate_give_up_margin`, `gate_give_up_blocks`, `gate_give_up_context_limit`: the handoff wasn't written in time, so compaction went ahead normally.
- `load_missing`: a handoff was requested but never written; the recovery notice was printed.
- `error`: the hook hit an exception and let compaction through.

The log alone can't tell a false alarm from a missed handoff, because both end in `load_missing`. The transcripts can, which is what `doctor` reads.

## Turning it off

Disable or uninstall the `pgmac-hook-compact-handoff` plugin. If the user added the CLAUDE.md section, `python3 scripts/setup.py remove-claude-md` removes it in its exact installed form. The git exclude and `idleCompaction: false` are harmless to leave; tell the user they're there.
