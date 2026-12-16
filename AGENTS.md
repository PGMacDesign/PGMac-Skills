# Working in this repo

This is a public repository of Agent Skills. Every commit is readable by anyone, so treat every line you write as published.

## Layout

- Skills live at `skills/<domain>/<skill>/SKILL.md`, exactly two levels under `skills/`.
- Each domain is declared in `skills/domains.json` (title and description) and ships as its own Claude Code plugin named `pgmac-<domain>`. Create a domain only when its first skill lands. Domain names are permanent once shipped, because renaming a plugin breaks existing installs.
- `templates/skill/SKILL.template.md` is the starting point for a new skill. It is not named `SKILL.md` on purpose: installers scan the whole repo when it has no skills yet, and would offer the template as a real one.
- Generated files, never edited by hand: `.claude-plugin/marketplace.json` and the skill tables in `README.md` between the `GENERATED SKILLS` markers. Run `npm run build` to refresh them.

## Skill rules

- `name` is lowercase kebab-case, matches its folder, and is unique across the whole repo (installers flatten domains, so two skills with one name collide). It never contains `anthropic` or `claude`.
- Required frontmatter: `name`, `description`, `license: MIT`, and `metadata` with quoted string values for `version` (semver), `status` (`beta` or `stable`) and `claude-app` (`yes` if it works in the Claude app, `no` if it needs Claude Code).
- Claude Code-only fields (`disable-model-invocation`, `argument-hint` and similar) are allowed. The ZIP build strips them for the Claude app.
- Skills are model-invoked by default. `disable-model-invocation: true` needs a `metadata.manual-only-reason`.
- Bump `metadata.version` whenever anything in a skill's folder changes. CI fails otherwise.
- Contributed skills keep `metadata.credits` naming the original author, even after heavy edits.
- Build and edit skills with the skill-creator skill.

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
- Third-party text, recipes or images copied verbatim.
- Em-dash characters. Use commas, colons, parentheses or separate sentences. CI enforces this.

## Workflow

- Run `npm run build` then `npm run check` before committing.
- Commit subjects: `<skill-or-area>: <lowercase imperative>`, for example `recipe-printables: handle handwritten photo input` or `ci: add version bump check`.
- Add a CHANGELOG entry for any user-visible skill change.
- Every PR body opens with the TLDR and Elevator pitch lines from the PR template.
