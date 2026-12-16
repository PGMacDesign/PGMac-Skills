# PGMac Skills

Practical skills that make Claude better at real things: at home, in the kitchen, at the workbench, at work, or in your code.

A skill is a folder of instructions Claude loads when a task calls for it. Install the ones you want, then just ask Claude for help the way you normally would. It picks up the right skill on its own.

## Install

Pick one route per skill. Installing the same skill two ways gives you duplicate copies.

<details open>
<summary><b>Claude app (desktop or web)</b></summary>

1. In the skill tables below, click **Download** next to the skill you want.
2. In the Claude app, open **Settings**, find **Skills**, and upload the ZIP.

Step-by-step with pictures: [Installing a skill in the Claude app](docs/install-claude-app.md).

Skills marked "Claude Code only" need a terminal on your computer and won't run in the app.

</details>

<details>
<summary><b>Claude Code</b></summary>

Add this repo as a plugin marketplace once:

```
/plugin marketplace add PGMacDesign/PGMac-Skills
```

Then install the domains you want. Each domain is its own plugin, so you only get what you install:

```
/plugin install pgmac-cooking@pgmac-skills
```

Get updates with `/plugin marketplace update pgmac-skills`.

</details>

<details>
<summary><b>Other agents (Codex, Cursor, Gemini CLI and more)</b></summary>

Use the [skills CLI](https://skills.sh):

```
npx skills add PGMacDesign/PGMac-Skills --skill <skill-name>
```

These skills are written for Claude. Other agents usually handle them fine, but they aren't tested there.

</details>

## Skills

<!-- BEGIN GENERATED SKILLS: edit with `npm run build`, not by hand -->

Skills are being added now. Check back soon.

<!-- END GENERATED SKILLS -->

**Status:** `stable` skills are ones I rely on. `beta` skills work but may still change shape.

## Contributing

Ideas, bug reports and new skills are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Security

Skills run with the same permissions as your agent. Read a skill before you install it. Any script a skill runs is named in its `SKILL.md`. To report a problem, see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
