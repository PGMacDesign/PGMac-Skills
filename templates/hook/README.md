# Hook template

A hook is a folder at `hooks/<name>/` and ships as its own plugin, `pgmac-hook-<name>`. The folder name is the hook's name: lowercase kebab-case, at most 64 characters, never containing `anthropic` or `claude`.

## Files

| File | Required | What it's for |
| --- | --- | --- |
| `hook.json` | yes | Metadata, see below. |
| `hooks.json` | yes | The Claude Code hook config, a top-level `"hooks"` object keyed by event name. The build copies it into the plugin's marketplace entry. |
| `README.md` | yes | What the hook does, why, and how to turn it off. |
| The script | yes | Whatever `hooks.json` runs. Every command runs a file under `${CLAUDE_PLUGIN_ROOT}/hooks/<name>/`. |
| `tests/` | yes | JSON cases, `test_*.py` unittest files directly in `tests/`, or both. `scripts/run-hook-tests.py` explains the case format. |
| `skills/<skill>/SKILL.md` | no | Companion skills that ship only in this hook's plugin, such as setup or diagnostics. Same rules as any skill, with `metadata.claude-app: "no"`. |

## `hook.json`

```json
{
  "title": "Example guard",
  "description": "One plain sentence, at most 200 characters, saying what the hook does.",
  "version": "0.1.0",
  "status": "beta",
  "license": "MIT"
}
```

| Field | Required | What it's for |
| --- | --- | --- |
| `title` | yes | Human name. |
| `description` | yes | At most 200 characters. The README and the plugin listing show it. |
| `version` | yes | Semver, starting at `"0.1.0"`. Bump it on every change in the folder. |
| `status` | yes | `"beta"` while it's settling, `"stable"` once it's proven. |
| `license` | yes | Always `"MIT"`. |
| `pairs-with` | no | Name of a skill under `skills/` that this hook works with. The README links the two. |
| `requires` | no | Skill names under `skills/` the hook needs. Installing the hook also installs their domain plugins. |
| `credits` | no | Original author, if the hook came from someone else. |

## A hook command

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [{ "type": "command", "command": "python3 \"${CLAUDE_PLUGIN_ROOT}/hooks/example-guard/guard.py\"" }]
      }
    ]
  }
}
```

Fail open: on anything the script can't read or doesn't expect, exit 0. To block, use the decision field the hooks reference gives for your event (for PreToolUse, `hookSpecificOutput.permissionDecision`). Exit code 2 blocks only on events that can block, and `"async": true` hooks never block. Blocking compaction from PreCompact needs Claude Code 2.1.105 or newer: if your hook relies on it, say so in its README. Separate matcher names with `|`, not commas or spaces.
