# Elevator pitch guard

A Claude Code hook that stops Claude from opening a pull request without an elevator pitch, in repositories that ask for one.

## What it does

Before Claude runs `gh pr create`, the hook checks two things:

1. **Does this repository ask for a pitch?** It looks for an `**Elevator pitch**` line in the repo's pull request template (`.github/pull_request_template.md`, the other standard locations, or any template in a `PULL_REQUEST_TEMPLATE` folder).
2. **Does the PR body have one?** If the template asks and the body has no `**Elevator pitch**` line, the hook blocks the command and tells Claude to add one, then try again.

In a repository whose template doesn't ask for a pitch, the hook does nothing. Installing it never blocks pull requests elsewhere.

It pairs with the [`feature-elevator-pitch`](../../skills/engineering/feature-elevator-pitch/SKILL.md) skill, which writes the line. The hook works without it: its message says what to add, and if the skill isn't installed, Claude is told to point you to it.

## What it reads, and when it lets things through

It checks a body passed with `--body` or `-b`, a heredoc, `--body-file` or `-F`, and `--body "$(cat file)"`. It follows a `cd folder &&` or `pushd folder &&` before `gh pr create`, including inside parentheses.

It fails open: the command goes ahead when there's no body to read (`--fill`, an interactive editor, `--body-file -`), when the body file can't be read, when `--repo` points at another repository whose template isn't on disk, or when anything unexpected happens. It never edits the body itself.

## Requirements

`python3` on your PATH. If it's missing, the hook can't run, and Claude Code lets the command through.

## Turning it off

Uninstall or disable the `pgmac-hook-elevator-pitch-guard` plugin. If you installed `pgmac-all` or `pgmac-hooks`, uninstall that bundle first, then disable this plugin; otherwise `claude plugin update` puts it back.

To stop it in just one repository, remove the Elevator pitch line from that repo's pull request template.
