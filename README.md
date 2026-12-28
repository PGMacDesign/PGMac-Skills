# PGMac Skills

Practical skills that make Claude better at real things: at home, in the kitchen, at the workbench, at work, or in your code.

A skill is a folder of instructions Claude loads when a task calls for it. Install the ones you want, then just ask Claude for help the way you normally would. It picks up the right skill on its own.

## Install

Pick one route per skill. Installing the same skill two ways gives you duplicate copies.

<details open>
<summary><b>Claude Code</b></summary>

Add this repo as a plugin marketplace once:

```
/plugin marketplace add PGMacDesign/PGMac-Skills
```

Needs Claude Code 2.1.79 or newer (check with `claude --version`). Older versions can't read this marketplace.

Install everything, every skill domain and every hook, in one step:

```
/plugin install pgmac-all@pgmac-skills
```

Or pick what you want. Each domain and each hook is its own plugin, so you only get what you install:

```
/plugin install pgmac-cooking@pgmac-skills
```

To keep everything but one piece: uninstall `pgmac-all`, then disable the plugin you don't want. The rest stay installed, but new domains and hooks no longer arrive on their own. Don't uninstall or disable a single piece while `pgmac-all` is installed: the next `claude plugin update pgmac-all@pgmac-skills` puts it back. Don't run `claude plugin prune` after uninstalling `pgmac-all`, because it removes everything it brought in.

Get updates with `/plugin marketplace update pgmac-skills`. If you installed `pgmac-all`, also run `claude plugin update pgmac-all@pgmac-skills` in a terminal, which installs any domains and hooks added since you installed it. Until you do, `pgmac-all` may show as failed to load; the plugins you already have keep working.

</details>

<details open>
<summary><b>Claude app (desktop or web)</b></summary>

The app takes one skill at a time, so there's no install-everything here.

1. In the skill tables below, click **Download** next to the skill you want.
2. In the Claude app, click **Plugins** in the sidebar, then **Add**, then **Upload plugin**, and pick the ZIP.

Step by step: [Installing a skill in the Claude app](docs/install-claude-app.md).

Skills marked "Claude Code only" need a terminal on your computer and won't run in the app. Hooks are Claude Code only.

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
| [`recipe-printables`](skills/cooking/recipe-printables/SKILL.md) | Turns a recipe from a video, link, pasted text or photo into a clean recipe note plus print-ready PDFs: a two-sided 5x7 card and a full-page recipe. | beta | 0.1.0 | [Download](https://github.com/PGMacDesign/PGMac-Skills/releases/latest/download/recipe-printables.zip) |

### Design

Skills for figuring out how something should look, and for seeing a visual change before you make it.

Claude Code: `/plugin install pgmac-design@pgmac-skills`

| Skill | What it does | Status | Version | Claude app |
| --- | --- | --- | --- | --- |
| [`before-after-mockup`](skills/design/before-after-mockup/SKILL.md) | Builds a self-contained HTML page showing a UI change side by side (current, proposed, intended) so you can see how it will look before changing any code. | beta | 0.1.0 | [Download](https://github.com/PGMacDesign/PGMac-Skills/releases/latest/download/before-after-mockup.zip) |
| [`design-grill-me`](skills/design/design-grill-me/SKILL.md) | Interviews you about how something should look, shows mood tiles to react to, and writes a design brief you can paste into any AI design or coding tool. | beta | 0.1.0 | [Download](https://github.com/PGMacDesign/PGMac-Skills/releases/latest/download/design-grill-me.zip) |
| [`html-flair`](skills/design/html-flair/SKILL.md) | Adds a light/dark toggle and a surprise animation button to standalone HTML pages, with a different surprise on every new page. | beta | 0.1.0 | [Download](https://github.com/PGMacDesign/PGMac-Skills/releases/latest/download/html-flair.zip) |

### Engineering

Skills for planning and building software that holds up.

Claude Code: `/plugin install pgmac-engineering@pgmac-skills`

| Skill | What it does | Status | Version | Claude app |
| --- | --- | --- | --- | --- |
| [`agent-instructions-migration`](skills/engineering/agent-instructions-migration/SKILL.md) | Re-checks one CLAUDE.md, AGENTS.md or SKILL.md against current Claude prompting guides and the live harness after a model change, then edits only the rules you pick. | beta | 0.1.0 | Claude Code only |
| [`derive-invariants`](skills/engineering/derive-invariants/SKILL.md) | Writes down the always-true rules (invariants) that a feature's async and stateful parts must obey, before anyone builds it. | beta | 0.1.0 | [Download](https://github.com/PGMacDesign/PGMac-Skills/releases/latest/download/derive-invariants.zip) |
| [`feature-elevator-pitch`](skills/engineering/feature-elevator-pitch/SKILL.md) | Turns a code change into a one-to-three sentence elevator pitch that says who benefits and how, in plain words instead of implementation details. Pairs with the [`pgmac-hook-elevator-pitch-guard`](hooks/elevator-pitch-guard/README.md) hook. | beta | 0.1.0 | [Download](https://github.com/PGMacDesign/PGMac-Skills/releases/latest/download/feature-elevator-pitch.zip) |
| [`process-runbook`](skills/engineering/process-runbook/SKILL.md) | Writes a one-off runbook for a procedure someone will run by hand: a copy-button HTML page plus matching markdown, with verified expected outputs, stop gates and a real rollback. | beta | 0.1.0 | [Download](https://github.com/PGMacDesign/PGMac-Skills/releases/latest/download/process-runbook.zip) |
| [`xcode-cache-prune`](skills/engineering/xcode-cache-prune/SKILL.md) | Finds and reclaims Xcode and IDE build caches nothing else cleans up, like DerivedData stranded by deleted git worktrees, and deletes only what you confirm. | beta | 0.1.0 | Claude Code only |

### Media

Skills for working with video and audio.

Claude Code: `/plugin install pgmac-media@pgmac-skills`

| Skill | What it does | Status | Version | Claude app |
| --- | --- | --- | --- | --- |
| [`youtube-qa`](skills/media/youtube-qa/SKILL.md) | Answers questions about a YouTube video from its transcript, citing [mm:ss] timestamps that link straight to that moment in the video. | beta | 0.1.0 | Claude Code only |

<!-- END GENERATED SKILLS -->

**Status:** `stable` skills are ones I rely on. `beta` skills work but may still change shape.

<!-- BEGIN GENERATED HOOKS: edit with `npm run build`, not by hand -->

## Hooks

Claude Code only. A hook runs on its own whenever its event fires, without being asked, so each one is its own plugin: install the ones you want, and uninstall one to turn it off. Read a hook's README before you install it.

If you installed `pgmac-all`, uninstalling a hook doesn't last: `claude plugin update pgmac-all@pgmac-skills` puts it back. To drop one hook, uninstall `pgmac-all` first, then disable the hook's plugin. After that, new domains and hooks no longer arrive on their own.

Every hook at once: `/plugin install pgmac-hooks@pgmac-skills`

| Hook | What it does | Status | Version | Install |
| --- | --- | --- | --- | --- |
| [`pgmac-hook-compact-handoff`](hooks/compact-handoff/README.md) | Before auto-compaction, has Claude write a handoff document with the full conversation in view, then loads it back in right after. Falls back to plain compaction. | beta | 0.1.0 | `/plugin install pgmac-hook-compact-handoff@pgmac-skills` |
| [`pgmac-hook-elevator-pitch-guard`](hooks/elevator-pitch-guard/README.md) | Reminds Claude to put an Elevator pitch line in every pull request it opens, or blocks the PR until it does. Best-effort. Pairs with the [`feature-elevator-pitch`](skills/engineering/feature-elevator-pitch/SKILL.md) skill. | beta | 0.1.0 | `/plugin install pgmac-hook-elevator-pitch-guard@pgmac-skills` |

<!-- END GENERATED HOOKS -->

## Contributing

Ideas, bug reports and new skills are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Security

Skills run with the same permissions as your agent. Read a skill before you install it. Any script a skill runs is named in its `SKILL.md`. Hooks run on their own, without being asked, on every tool call or event they match, so read a hook's README before you install it. To report a problem, see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
