# Enforcement inventory and Move-to-enforcement cards

Read in Step 3b. A rule that must hold every time belongs in a mechanism Claude Code executes (a deny rule, a hook, a managed setting, CI), plus one plain sentence in the file, because auto mode and other readers still read the file. Prose alone is "up to the model".

## Contents

- [What to read](#what-to-read)
- [Grading a rule](#grading-a-rule)
- [Checks that find gaps](#checks-that-find-gaps)
- [Choosing the mechanism](#choosing-the-mechanism)
- [The card](#the-card)

## What to read

Read only; this step changes nothing.

- `permissions` (`allow`, `deny`, `ask`, `defaultMode`) in every settings scope that applies: `~/.claude/settings.json`, the project's `.claude/settings.json` and `.claude/settings.local.json`, and managed settings if present.
- Hooks wired in those settings and in enabled plugins. For each, read the script's docstring and its matcher, so you know what it blocks and what it lets through.
- `claude auto-mode config` diffed against `claude auto-mode defaults`, to see what the classifier already refuses and what the owner tuned.
- CI workflows (`.github/workflows/`, `.circleci/` or whatever the repo uses) for checks that enforce a repo rule.
- For delegation caps: settings or env vars that bound subagents, if the docs name them.

Record a one-line summary for the report's Enforcement row.

## Grading a rule

For each rule a tool call could violate (the E flag from Step 1b), grade per consumer:

| Grade | Meaning |
|---|---|
| deterministic | a deny rule or wired hook blocks it every time |
| classifier | auto mode's classifier would usually stop it |
| undercut | a specific allow rule lets the call skip the classifier |
| partial | a mechanism covers some forms (a hook that blocks Bash deletes but not moves) |
| prose only | nothing but the sentence |

Harness and auto-mode defaults count only if they are Anthropic's (`claude auto-mode defaults`, the system prompt). The owner's own files, memory, hooks and settings show a rule enforced, never a rule redundant.

## Checks that find gaps

- **Allow rules that pre-empt a guardrail.** A specific allow such as `Bash(git push *)` usually runs without the classifier seeing it, and also matches `git push --force`. Raise any allow rule that overlaps a guardrail as a question on the card, not as a finding.
- **Bash rules see command text only.** `sh -c "..."`, a script file, or an alias slips past a pattern written for the bare command.
- **Hooks that are only preferences.** Claude Code's best-practices page calls these out too: a hook enforcing something the owner would happily bend is friction. Mention it under "Checked and left alone".

## Choosing the mechanism

Match the mechanism to the rule's shape, or the enforcement changes the rule:

- **Unconditional** ("never X"): a deny rule, or the classifier's hard-deny list.
- **Allowed with permission** ("not without my explicit permission"): a soft-deny entry or a hook that returns `ask`. Never a deny: a deny drops the exception the owner wrote.
- **Context-dependent** ("merges OK except in org Y"): a hook that inspects the command or remote.

These vary by Claude Code version, so check the current docs or `claude --help` before proposing: whether `ask` rules still prompt under auto mode, the settings key (if any) that controls commit attribution, and whether auto mode treats a broad `Bash(gh:*)` allow as pre-empting the classifier.

## The card

A Move to enforcement card carries:
- the rule's sentence, quoted, under "Stays in the file, unchanged";
- the exact mechanism: the settings JSON fragment, or the hook's event, matcher, and what it checks and returns;
- one input the mechanism must block and one it must allow, so the owner can test it;
- the current grade and the gap, on the Why line.

Applying it is not this skill's edit: after the owner picks the card, hand the spec to the `update-config` skill if it is available, or give the owner the fragment to apply. The audited file does not change.
