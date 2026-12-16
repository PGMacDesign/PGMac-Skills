# Contributing

Thanks for helping out. Here is where each kind of contribution goes.

| You have... | Do this |
| --- | --- |
| A skill that misbehaved | Open a [bug report](https://github.com/PGMacDesign/PGMac-Skills/issues/new?template=bug.yml) |
| An idea for a new skill | Open a [skill idea](https://github.com/PGMacDesign/PGMac-Skills/issues/new?template=skill-idea.yml) |
| A fix for an existing skill | Open a pull request |
| A new skill you've built | Open a pull request (read below first) |

## New skills

New skills are welcome. The bar is that the skill is genuinely useful to someone, not just a neat demo.

Expect changes. I usually rework a contributed skill before merging it, sometimes heavily, so it matches the rest of the repo. You keep the credit: your name stays in the skill's `metadata.credits` even if the final version looks quite different.

## Building a skill

1. Copy `templates/skill/SKILL.template.md` to `skills/<domain>/<your-skill-name>/SKILL.md`. The folder name and the `name` field must match, and the name must be unique across the repo.
2. Fill in the frontmatter and instructions. The template's README explains every field.
3. If it belongs to a new domain, add the domain to `skills/domains.json`.
4. Run `npm install` once, then `npm run build` and `npm run check`.
5. Open a pull request and fill in the template.

[AGENTS.md](AGENTS.md) has the full rules. They apply to people as much as to agents.

## Changing a skill

Bump `metadata.version` in the skill's frontmatter (patch for fixes, minor for new behavior, major for anything that changes how people use it) and add a line to [CHANGELOG.md](CHANGELOG.md). CI checks the version bump.

## Before you open a PR

- Only contribute work you wrote or have the right to share under the MIT license.
- No secrets, personal details, or text, recipes or images copied from elsewhere.
- No em-dash characters. CI will flag them.

## Contact

Anything that doesn't fit an issue: skills@pgmacdesign.com
