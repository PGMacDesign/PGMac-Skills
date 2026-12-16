# PGMac Skills

Practical skills that make Claude better at real things: at home, in the kitchen, at the workbench, at work, or in your code.

A skill is a folder of instructions Claude loads when a task calls for it. Install the ones you want, then just ask Claude for help the way you normally would. It picks up the right skill on its own.

## Install

Pick one route per skill. Installing the same skill two ways gives you duplicate copies.

<details open>
<summary><b>Claude app (desktop or web)</b></summary>

1. In the skill tables below, click **Download** next to the skill you want.
2. In the Claude app, click **Plugins** in the sidebar, then **Add**, then **Upload plugin**, and pick the ZIP.

Step by step: [Installing a skill in the Claude app](docs/install-claude-app.md).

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

### Cooking

Skills for the kitchen: capturing, cleaning up and printing recipes, and more to come.

Claude Code: `/plugin install pgmac-cooking@pgmac-skills`

| Skill | What it does | Status | Version | Claude app |
| --- | --- | --- | --- | --- |
| [`recipe-printables`](skills/cooking/recipe-printables/SKILL.md) | Turns a recipe from a cooking video, a recipe link, pasted text or a photo of a handwritten or cookbook page into a clean recipe note plus two print-ready PDFs: a two-sided 5x7 recipe card and a full-page US Letter recipe. | beta | 0.1.0 | Claude Code only |

### Design

Skills for figuring out how something should look, and for seeing a visual change before you make it.

Claude Code: `/plugin install pgmac-design@pgmac-skills`

| Skill | What it does | Status | Version | Claude app |
| --- | --- | --- | --- | --- |
| [`before-after-mockup`](skills/design/before-after-mockup/SKILL.md) | Builds a single self-contained HTML page that shows a UI change side by side (current, proposed and optionally the intended design) so you can see how it will look before any code changes. | beta | 0.1.0 | [Download](https://github.com/PGMacDesign/PGMac-Skills/releases/latest/download/before-after-mockup.zip) |
| [`design-grill-me`](skills/design/design-grill-me/SKILL.md) | Interviews someone who doesn't know what they want visually, shows them rendered mood tiles to react to, and turns their reactions into a Markdown design brief they can paste into any AI design or coding tool (Claude Design, v0, Lovable, Cursor and the like). | beta | 0.1.0 | [Download](https://github.com/PGMacDesign/PGMac-Skills/releases/latest/download/design-grill-me.zip) |
| [`html-flair`](skills/design/html-flair/SKILL.md) | Gives every standalone HTML page you make a house style: a sun/moon light-dark toggle plus a surprise button that fires a small animation, different on every new page thanks to a randomizer with no-repeat history. | beta | 0.1.0 | [Download](https://github.com/PGMacDesign/PGMac-Skills/releases/latest/download/html-flair.zip) |

### Engineering

Skills for planning and building software that holds up.

Claude Code: `/plugin install pgmac-engineering@pgmac-skills`

| Skill | What it does | Status | Version | Claude app |
| --- | --- | --- | --- | --- |
| [`derive-invariants`](skills/engineering/derive-invariants/SKILL.md) | Writes down the always-true rules (invariants) that a feature's async and stateful parts must obey, before anyone builds it. | beta | 0.1.0 | [Download](https://github.com/PGMacDesign/PGMac-Skills/releases/latest/download/derive-invariants.zip) |

### Media

Skills for working with video and audio.

Claude Code: `/plugin install pgmac-media@pgmac-skills`

| Skill | What it does | Status | Version | Claude app |
| --- | --- | --- | --- | --- |
| [`youtube-qa`](skills/media/youtube-qa/SKILL.md) | Answers questions about a YouTube video from its transcript, citing [mm:ss] timestamps that link straight to that moment in the video. | beta | 0.1.0 | Claude Code only |

<!-- END GENERATED SKILLS -->

**Status:** `stable` skills are ones I rely on. `beta` skills work but may still change shape.

## Contributing

Ideas, bug reports and new skills are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Security

Skills run with the same permissions as your agent. Read a skill before you install it. Any script a skill runs is named in its `SKILL.md`. To report a problem, see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
