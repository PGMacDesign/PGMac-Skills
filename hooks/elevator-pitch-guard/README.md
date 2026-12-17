# Elevator pitch guard

A Claude Code hook that reminds Claude to say who a pull request helps and why, in an `> **Elevator pitch**` line, whenever it opens one. Set to `required`, it blocks the PR until the line is there.

## What it does

When Claude runs `gh pr create` and the PR body has no `**Elevator pitch**` line, the hook steps in. What it does depends on one setting, `PGMAC_ELEVATOR_PITCH`:

| Setting | What happens |
| --- | --- |
| `optional` (default) | The PR goes ahead, and Claude is told to add the pitch to it right after. |
| `required` | The command is blocked until the body has the pitch. |
| `off` | Nothing. |

Any other value counts as `optional`. The pitch line can sit anywhere in the body, any capitalization counts, and a line inside an HTML comment (`<!-- ... -->`) doesn't.

It applies to every pull request Claude opens, in every repository. Installing the hook is the opt-in.

It pairs with the [`feature-elevator-pitch`](../../skills/engineering/feature-elevator-pitch/SKILL.md) skill, which writes the line, and installing the hook installs that skill's plugin (`pgmac-engineering`) too.

## Changing the setting

Add it to the `env` block of a Claude Code settings file:

```json
{
  "env": {
    "PGMAC_ELEVATOR_PITCH": "required"
  }
}
```

Put it in `~/.claude/settings.json` to apply everywhere, or in a repository's `.claude/settings.json` (shared with the team) or `.claude/settings.local.json` (just you) to apply to one repo. A new session picks it up.

## It's a best-effort reminder

The hook reads the command before it runs, so it can only check a body it can see. It reads the command as shell, so only a real `gh pr create` counts; a command that merely mentions it, like an `echo`, is left alone. It checks:

- literal text passed with `--body` or `-b`
- a heredoc, `--body "$(cat <<'EOF' ... EOF)"`, when its delimiter is quoted or its text has no `$` or backticks for the shell to expand
- `--body "$(cat file)"`
- `--body-file` or `-F`

Anything else goes through without a word: no body (`--fill`, an editor), a body built from a variable or other shell expansion, a body file whose name appears earlier in the same command or in any heredoc in it (it may be rewritten before `gh` reads it), a body that joins a heredoc to other text, a relative body file after a `cd`, `--body-file -` or `/dev/stdin`, an unreadable file, quoting it can't parse, or anything unexpected. So it may occasionally miss a PR without a pitch, and in rare cases it may nudge or block one that has a pitch it couldn't see. With the default `optional` setting, a wrong call costs nothing but a note to Claude. It never edits a PR itself.

## Requirements

`python3` on your PATH. If it's missing, the hook can't run, and Claude Code lets the command through.

## Turning it off

Set `PGMAC_ELEVATOR_PITCH` to `off`, as above. That's the simplest way, and it works even if you installed `pgmac-all` or `pgmac-hooks`.

To remove it entirely, uninstall or disable the `pgmac-hook-elevator-pitch-guard` plugin. If you installed `pgmac-all` or `pgmac-hooks`, uninstall that bundle first, then disable this plugin; otherwise `claude plugin update` puts it back.
