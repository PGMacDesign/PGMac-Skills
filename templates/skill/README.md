# Skill template

Copy `SKILL.template.md` to `skills/<domain>/<your-skill-name>/SKILL.md`. The template file has a different name so skill installers never mistake it for a real skill.

## Frontmatter fields

| Field | Required | What it's for |
| --- | --- | --- |
| `name` | yes | Lowercase kebab-case, at most 64 characters. Must match the folder name and be unique across the repo. Can't contain `anthropic` or `claude`. |
| `description` | yes | At most 200 characters, the Claude app's limit ([help center](https://support.claude.com/en/articles/12512198-how-to-create-custom-skills)). One plain sentence on what the skill does. The README shows it to people. |
| `when_to_use` | recommended | Claude Code only, stripped from app ZIPs. The full trigger detail: "Use when..." with example phrasings, and "Not for..." if it could be confused with another skill. Write this first, then condense it into `description`. `description` plus `when_to_use` must stay under 1536 characters. |
| `license` | yes | Always `MIT`. |
| `metadata.version` | yes | Semver as a quoted string, starting at `"0.1.0"`. Bump it on every change. |
| `metadata.status` | yes | `"beta"` while it's settling, `"stable"` once it's proven. |
| `metadata.claude-app` | yes | `"yes"` if it works in the Claude app (no terminal or local files needed), `"no"` if it needs Claude Code. Only `"yes"` skills get a download link. |
| `metadata.credits` | no | Original author, if the skill came from someone else. |
| `disable-model-invocation` | no | Claude Code only. `true` means the skill runs only when typed as a slash command. Requires `metadata.manual-only-reason`. |
| `argument-hint` | no | Claude Code only. Hint shown after the slash command, like `"<url> [question]"`. |

All `metadata` values must be quoted strings.

## Writing tips

- Write for a capable reader. Include what Claude wouldn't know on its own: your defaults, conventions and gotchas.
- Give one recommended approach, not a menu.
- Keep `SKILL.md` under about 500 lines. Put long reference material in sibling files and link to them.
- Explain why a rule exists. Claude follows reasons better than bare commands.
