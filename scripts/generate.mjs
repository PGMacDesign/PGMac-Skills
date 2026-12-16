// Renders the generated files (marketplace.json and the README skill tables)
// from the skill folders and skills/domains.json. Used by build.mjs to write
// them and by check.mjs to prove the committed copies are current.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ROOT, REPO, MARKETPLACE_NAME, PLUGIN_PREFIX, OWNER, loadDomains, loadSkills, firstSentence } from "./lib.mjs";

export const README_FILE = join(ROOT, "README.md");
export const MARKETPLACE_FILE = join(ROOT, ".claude-plugin", "marketplace.json");
export const BEGIN = "<!-- BEGIN GENERATED SKILLS: edit with `npm run build`, not by hand -->";
export const END = "<!-- END GENERATED SKILLS -->";

function groupByDomain(skills) {
  const domains = loadDomains();
  const groups = [];
  for (const key of Object.keys(domains).sort()) {
    const members = skills.filter((s) => s.domain === key && s.data).sort((a, b) => a.data.name.localeCompare(b.data.name));
    if (members.length) groups.push({ key, ...domains[key], skills: members });
  }
  return groups;
}

export function renderMarketplace(skills = loadSkills()) {
  const marketplace = {
    name: MARKETPLACE_NAME,
    owner: OWNER,
    metadata: {
      description: "Practical skills that make Claude better at real things: at home, in the kitchen, at the workbench, at work, or in your code.",
    },
    plugins: groupByDomain(skills).map((g) => ({
      name: `${PLUGIN_PREFIX}${g.key}`,
      description: g.description,
      source: "./",
      strict: false,
      skills: g.skills.map((s) => `./${s.dir}`),
    })),
  };
  return JSON.stringify(marketplace, null, 2) + "\n";
}

const cell = (s) => String(s).replace(/\|/g, "\\|");

export function renderSkillTables(skills = loadSkills()) {
  const groups = groupByDomain(skills);
  if (!groups.length) return "Skills are being added now. Check back soon.";
  return groups
    .map((g) => {
      const rows = g.skills.map((s) => {
        const m = s.data.metadata;
        const app = m["claude-app"] === "yes" ? `[Download](https://github.com/${REPO}/releases/latest/download/${s.data.name}.zip)` : "Claude Code only";
        return `| [\`${s.data.name}\`](${s.dir}/SKILL.md) | ${cell(firstSentence(s.data.description))} | ${m.status} | ${m.version} | ${app} |`;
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

export function renderReadme(skills = loadSkills()) {
  const current = readFileSync(README_FILE, "utf8");
  const start = current.indexOf(BEGIN);
  const end = current.indexOf(END);
  if (start === -1 || end === -1 || end < start) throw new Error(`README.md is missing the generated-section markers`);
  return current.slice(0, start + BEGIN.length) + "\n\n" + renderSkillTables(skills) + "\n\n" + current.slice(end);
}
