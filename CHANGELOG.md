# Changelog

Newest first. Each entry names the skill and its new version.

## Unreleased

- `xcode-cache-prune` 0.1.0: find Xcode and IDE build caches nothing else cleans up (DerivedData stranded by deleted worktrees, stale IDE version roots), report them, and delete only what you confirm.
- `agent-instructions-migration` 0.1.0: when the Claude model changes, re-check one CLAUDE.md, AGENTS.md or SKILL.md against the live prompting guides and Claude Code defaults, report each finding as an HTML decision card, and edit only the cards you pick.
- `process-runbook` 0.1.0: write a one-off runbook for a procedure someone will run by hand, as a copy-button HTML page plus matching markdown, with verified expected outputs, stop gates and a real rollback.
- `pgmac-hook-compact-handoff` 0.1.0: before auto-compaction, has Claude write a handoff document with the full conversation in view, then loads it back in right after; falls back to plain compaction. Includes the `compact-handoff` setup skill. Handoff content rules from Matt Pocock's `handoff` skill (MIT).
- `pgmac-hook-elevator-pitch-guard` 0.1.0: reminds Claude to add an Elevator pitch line to every pull request it opens, or blocks the PR until it does (`PGMAC_ELEVATOR_PITCH`: optional by default, required, or off). Installing it also installs `pgmac-engineering`.
- `feature-elevator-pitch` 0.1.0: turn a code change into a one-to-three sentence pitch that says who benefits and how.
- Claude Code: install everything with `/plugin install pgmac-all@pgmac-skills`. The marketplace now needs Claude Code 2.1.79 or newer. The README now lists Claude Code first and opens both install routes.
- The repo can now ship Claude Code hooks, each as its own `pgmac-hook-<name>` plugin.

## 2026-12-16

First skills.

- `recipe-printables` 0.1.0: turn a recipe from a video, link, pasted text or photo into a clean note plus a printable 5x7 card and full-page PDF.
- `design-grill-me` 0.1.0: interview someone with no visual direction, show mood tiles, and write a design brief for any AI design or coding tool.
- `before-after-mockup` 0.1.0: render a UI change side by side (current, proposed, intent) before writing code.
- `html-flair` 0.1.0: give standalone HTML pages a light/dark toggle and a different surprise animation every time.
- `derive-invariants` 0.1.0: write down the always-true rules for a feature's async and stateful parts before building it.
- `youtube-qa` 0.1.0: answer questions about a YouTube video with timestamped citations and deep links.
