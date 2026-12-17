// Renders the generated files (marketplace.json and the README skill and hook
// tables) from the skill and hook folders and skills/domains.json. Used by
// build.mjs to write them and by check.mjs to prove the committed copies are
// current.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import {
  ROOT,
  REPO,
  MARKETPLACE_NAME,
  PLUGIN_PREFIX,
  ALL_PLUGIN,
  HOOKS_PLUGIN,
  OWNER,
  loadDomains,
  loadSkills,
  loadCompanionSkills,
  loadHooks,
} from "./lib.mjs";

export const README_FILE = join(ROOT, "README.md");
export const MARKETPLACE_FILE = join(ROOT, ".claude-plugin", "marketplace.json");
export const BEGIN = "<!-- BEGIN GENERATED SKILLS: edit with `npm run build`, not by hand -->";
export const END = "<!-- END GENERATED SKILLS -->";
export const HOOKS_BEGIN = "<!-- BEGIN GENERATED HOOKS: edit with `npm run build`, not by hand -->";
export const HOOKS_END = "<!-- END GENERATED HOOKS -->";

// Everything the generators read, loaded once.
export function loadRepo() {
  return { skills: loadSkills(), companions: loadCompanionSkills(), hooks: loadHooks() };
}

function groupByDomain(skills) {
  const domains = loadDomains();
  const groups = [];
  for (const key of Object.keys(domains).sort()) {
    const members = skills.filter((s) => s.domain === key && s.data).sort((a, b) => a.data.name.localeCompare(b.data.name));
    if (members.length) groups.push({ key, ...domains[key], skills: members });
  }
  return groups;
}

const validHooks = (hooks) => hooks.filter((h) => h.meta && h.config?.hooks);

function requiredDomains(h, skills) {
  const plugins = [...new Set((h.meta.requires ?? []).map((name) => skills.find((s) => s.data?.name === name)?.domain).filter(Boolean))]
    .sort()
    .map((d) => `${PLUGIN_PREFIX}${d}`);
  return plugins.length ? { dependencies: plugins } : {};
}

export function renderMarketplace({ skills, companions, hooks } = loadRepo()) {
  const domainPlugins = groupByDomain(skills).map((g) => ({
    name: `${PLUGIN_PREFIX}${g.key}`,
    description: g.description,
    source: "./",
    strict: false,
    skills: g.skills.map((s) => `./${s.dir}`),
  }));

  // Every plugin shares the repo root as its source, so each hook plugin carries
  // its own hooks inline, copied from hooks/<name>/hooks.json. A marketplace
  // entry accepts only the inline form (a file path loads nothing), and a
  // repo-root hooks/hooks.json would load into every plugin.
  const hookPlugins = validHooks(hooks).map((h) => ({
    name: h.plugin,
    description: h.meta.description,
    source: "./",
    strict: false,
    skills: companions
      .filter((c) => c.hook === h.name && c.data)
      .sort((a, b) => a.data.name.localeCompare(b.data.name))
      .map((c) => `./${c.dir}`),
    hooks: h.config.hooks,
    // Installing the hook also installs the domain plugins of the skills it requires.
    ...requiredDomains(h, skills),
  }));

  const bundles = [];
  if (domainPlugins.length || hookPlugins.length)
    bundles.push({
      name: ALL_PLUGIN,
      description: "Everything in this marketplace: every skill domain and every hook, installed in one step.",
      source: "./",
      strict: false,
      skills: [],
      dependencies: [...domainPlugins, ...hookPlugins].map((p) => p.name),
    });
  if (hookPlugins.length)
    bundles.push({
      name: HOOKS_PLUGIN,
      description: "Every hook in this marketplace, with no skill domains.",
      source: "./",
      strict: false,
      skills: [],
      dependencies: hookPlugins.map((p) => p.name),
    });

  const marketplace = {
    name: MARKETPLACE_NAME,
    owner: OWNER,
    metadata: {
      description: "Practical skills that make Claude better at real things: at home, in the kitchen, at the workbench, at work, or in your code.",
    },
    plugins: [...bundles, ...domainPlugins, ...hookPlugins],
  };
  return JSON.stringify(marketplace, null, 2) + "\n";
}

const cell = (s) => String(s).replace(/\|/g, "\\|");

export function renderSkillTables({ skills, hooks } = loadRepo()) {
  const groups = groupByDomain(skills);
  if (!groups.length) return "Skills are being added now. Check back soon.";
  const pairedHooks = validHooks(hooks).filter((h) => h.meta["pairs-with"]);
  return groups
    .map((g) => {
      const rows = g.skills.map((s) => {
        const m = s.data.metadata;
        const app = m["claude-app"] === "yes" ? `[Download](https://github.com/${REPO}/releases/latest/download/${s.data.name}.zip)` : "Claude Code only";
        const pairs = pairedHooks
          .filter((h) => h.meta["pairs-with"] === s.data.name)
          .map((h) => ` Pairs with the [\`${h.plugin}\`](${h.dir}/README.md) hook.`)
          .join("");
        return `| [\`${s.data.name}\`](${s.dir}/SKILL.md) | ${cell(s.data.description + pairs)} | ${m.status} | ${m.version} | ${app} |`;
      });
      return [
        `### ${g.title}`,
        "",
        g.description,
        "",
        `Claude Code: \`/plugin install ${PLUGIN_PREFIX}${g.key}@${MARKETPLACE_NAME}\``,
        "",
        "| Skill | What it does | Status | Version | Claude app |",
        "| --- | --- | --- | --- | --- |",
        ...rows,
      ].join("\n");
    })
    .join("\n\n");
}

export function renderHookTables({ skills, hooks } = loadRepo()) {
  const valid = validHooks(hooks);
  if (!valid.length) return "";
  const rows = valid.map((h) => {
    const m = h.meta;
    const paired = m["pairs-with"] && skills.find((s) => s.data?.name === m["pairs-with"]);
    const pairs = paired ? ` Pairs with the [\`${paired.data.name}\`](${paired.dir}/SKILL.md) skill.` : "";
    return `| [\`${h.plugin}\`](${h.dir}/README.md) | ${cell(m.description + pairs)} | ${m.status} | ${m.version} | \`/plugin install ${h.plugin}@${MARKETPLACE_NAME}\` |`;
  });
  return [
    "## Hooks",
    "",
    "Claude Code only. A hook runs on its own whenever its event fires, without being asked, so each one is its own plugin: install the ones you want, and uninstall one to turn it off. Read a hook's README before you install it.",
    "",
    "If you installed `pgmac-all`, uninstalling a hook doesn't last: `claude plugin update pgmac-all@pgmac-skills` puts it back. To drop one hook, uninstall `pgmac-all` first, then disable the hook's plugin. After that, new domains and hooks no longer arrive on their own.",
    "",
    `Every hook at once: \`/plugin install ${HOOKS_PLUGIN}@${MARKETPLACE_NAME}\``,
    "",
    "| Hook | What it does | Status | Version | Install |",
    "| --- | --- | --- | --- | --- |",
    ...rows,
  ].join("\n");
}

function replaceBetween(text, begin, end, content) {
  const start = text.indexOf(begin);
  const stop = text.indexOf(end);
  if (start === -1 || stop === -1 || stop < start) throw new Error(`README.md is missing the "${begin}" / "${end}" markers`);
  return text.slice(0, start + begin.length) + "\n\n" + (content ? content + "\n\n" : "") + text.slice(stop);
}

export function renderReadme(repo = loadRepo()) {
  let out = readFileSync(README_FILE, "utf8");
  out = replaceBetween(out, BEGIN, END, renderSkillTables(repo));
  out = replaceBetween(out, HOOKS_BEGIN, HOOKS_END, renderHookTables(repo));
  return out;
}
