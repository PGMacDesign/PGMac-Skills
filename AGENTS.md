# Working in this repo

This is a public repository of Agent Skills and Claude Code hooks. Every commit is readable by anyone, so treat every line you write as published.

## Layout

- Skills live at `skills/<domain>/<skill>/SKILL.md`, exactly two levels under `skills/`.
- Each domain is declared in `skills/domains.json` (title and description) and ships as its own Claude Code plugin named `pgmac-<domain>`. Create a domain only when its first skill lands. Domain names are permanent once shipped, because renaming a plugin breaks existing installs.
- `templates/skill/SKILL.template.md` is the starting point for a new skill. It is not named `SKILL.md` on purpose: installers scan the whole repo when it has no skills yet, and would offer the template as a real one.
- Hooks live at `hooks/<name>/`, and each ships as its own plugin named `pgmac-hook-<name>`, never inside a domain plugin, so a user can turn one hook off without losing anything else. Hook names are permanent once shipped, like domain names. `templates/hook/README.md` lists the files a hook folder needs.
- Never put a file directly in `hooks/`. Every plugin uses the repo root as its source, and Claude Code loads `hooks/hooks.json` by default, so a file there would load into every plugin.
- The build generates the bundles: `pgmac-all` (every domain and every hook) and, once at least one hook exists, `pgmac-hooks` (every hook). Domains can't be named `all` or `hooks`, or start with `hook-`.
- Generated files, never edited by hand: `.claude-plugin/marketplace.json` and the tables in `README.md` between the `GENERATED SKILLS` and `GENERATED HOOKS` markers. Run `npm run build` to refresh them.

## Skill rules

- `name` is lowercase kebab-case, matches its folder, and is unique across the whole repo (installers flatten domains, so two skills with one name collide). It never contains `anthropic` or `claude`.
- Required frontmatter: `name`, `description`, `license: MIT`, and `metadata` with quoted string values for `version` (semver), `status` (`beta` or `stable`) and `claude-app` (`yes` if it works in the Claude app, `no` if it needs Claude Code).
- Claude Code-only fields (`disable-model-invocation`, `argument-hint` and similar) are allowed. The ZIP build strips them for the Claude app.
- Skills are model-invoked by default. `disable-model-invocation: true` needs a `metadata.manual-only-reason`.
- Bump `metadata.version` whenever anything in a skill's folder changes. CI fails otherwise.
- Contributed skills keep `metadata.credits` naming the original author, even after heavy edits.
- Build and edit skills with the skill-creator skill.

## Hook rules

- `hook.json` holds the metadata: `title`, `description` (at most 200 characters), `version` (semver), `status` (`beta` or `stable`), `license: MIT`, and optionally `pairs-with` (a skill the hook works with, cross-linked in the README), `requires` (skills it needs; installing the hook also installs their domain plugins) and `credits`.
- `hooks.json` holds the Claude Code hook config. The build copies it inline into the plugin's marketplace entry, because a marketplace entry can't point at a hooks file. Every command runs a file under `${CLAUDE_PLUGIN_ROOT}/hooks/<name>/`.
- A hook fails open: on input it can't read, or anything unexpected, it exits 0 and lets the action through. On events that can block (PreToolUse, Stop, PreCompact and others in the hooks reference), exit code 2 blocks, and so does `python3` when it can't find its script, so a wrong path in `hooks.json` blocks every matching call. `check.mjs` refuses missing scripts, and the hook tests catch the rest. The test runner models only the events in its `EVENTS` table and counts only the decisions Claude Code honors for each. It follows current Claude Code: PreCompact blocking needs Claude Code 2.1.105 or newer, older than the marketplace minimum, so a hook that relies on it says so in its README.
- A hook works standalone, like a skill. If it pairs with a skill, its messages name the skill and what to do when it's missing.
- Every hook has tests in `tests/`: JSON cases, `test_*.py` unittest files, or both. `scripts/run-hook-tests.py` explains the case format. Cover both directions: what the hook must block and what it must let through.
- Bump `version` in `hook.json` whenever anything in the hook's folder changes. CI fails otherwise.
- A hook's companion skills live at `hooks/<name>/skills/<skill>/SKILL.md` and ship only in that hook's plugin. They follow every skill rule, and `metadata.claude-app` is always `"no"`.
- `README.md` in the hook folder says what the hook does, why, and how to turn it off.

## Writing skills

- Two fields share the job of describing a skill. Write the long one first, then condense:
  - `when_to_use` (Claude Code only, stripped from Claude app ZIPs) holds the full trigger detail: "Use when..." with example phrasings, situations where the user never names the topic, and "Not for..." exclusions so the skill does not fire on unrelated work. Claude Code appends it to `description`, and the two together must stay under 1536 characters.
  - `description` is at most 200 characters: one plain sentence saying what the skill does. The Claude app rejects anything longer ([help center](https://support.claude.com/en/articles/12512198-how-to-create-custom-skills)), and the README shows it to people.
- Keep `SKILL.md` lean. Move long reference material into sibling files one level deep and point to them from `SKILL.md`.
- Every skill works standalone. Domains install separately and the Claude app takes one ZIP at a time, so a skill can never count on another being present. It may use another skill by name ("use the X skill if it's available") but must say what it does when that skill is missing. Never link into another skill's folder.
- Any script a skill runs lives in its folder and is named in `SKILL.md`, with what it installs and whether it uses the network.
- No time-sensitive claims ("the latest version is...").

## Never commit

- Personal info, absolute home-directory paths, employer or internal names, secrets or tokens.
- Third-party text, recipes or images copied verbatim, unless its license allows copying and its license notice ships alongside it (for example a `THIRD_PARTY_NOTICES.md` in the hook or skill folder).
- Em-dash characters. Use commas, colons, parentheses or separate sentences. CI enforces this.

## Workflow

- Run `npm run build` then `npm run check` before committing. After changing hook tooling, also run `npm run smoke`, which installs everything with a fixture hook into a throwaway Claude Code config.
- Commit subjects: `<skill-or-area>: <lowercase imperative>`, for example `recipe-printables: handle handwritten photo input` or `ci: add version bump check`.
- Add a CHANGELOG entry for any user-visible skill or hook change.
- Every PR body opens with the TLDR and Elevator pitch lines from the PR template.
