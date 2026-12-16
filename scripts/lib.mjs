// Shared helpers for the build, check and release scripts.
import { readFileSync, readdirSync, existsSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import YAML from "yaml";

export const ROOT = fileURLToPath(new URL("..", import.meta.url));
export const SKILLS_DIR = join(ROOT, "skills");
export const DOMAINS_FILE = join(SKILLS_DIR, "domains.json");

export const REPO = "PGMacDesign/PGMac-Skills";
export const MARKETPLACE_NAME = "pgmac-skills";
export const PLUGIN_PREFIX = "pgmac-";
export const OWNER = { name: "PGMacDesign", email: "skills@pgmacdesign.com" };

// Fields the Agent Skills spec allows. The Claude app rejects anything else on
// upload, so built ZIPs keep only these.
export const SPEC_FIELDS = ["name", "description", "license", "compatibility", "metadata", "allowed-tools"];

// Claude Code reads these too. Allowed in source, stripped from ZIPs. Anything
// outside both lists fails the check, which catches typos like `discription`.
export const CLAUDE_CODE_FIELDS = [
  "when_to_use",
  "disable-model-invocation",
  "user-invocable",
  "argument-hint",
  "model",
  "effort",
  "context",
  "agent",
  "paths",
  "hooks",
];

// Claude app upload limit for description:
// https://support.claude.com/en/articles/12512198-how-to-create-custom-skills
export const DESCRIPTION_MAX = 200;
// Claude Code truncates description + when_to_use at this length in its skill listing.
export const LISTING_MAX = 1536;

export const STATUSES = ["beta", "stable"];
export const CLAUDE_APP_VALUES = ["yes", "no"];
export const SEMVER = /^\d+\.\d+\.\d+$/;
export const NAME_RE = /^[a-z0-9]+(-[a-z0-9]+)*$/;

const FRONTMATTER = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?/;

export function splitFrontmatter(text) {
  const m = text.match(FRONTMATTER);
  if (!m) return null;
  return { yaml: m[1], body: text.slice(m[0].length) };
}

// Strict parse with the same `yaml` package the skills.sh installer uses, so a
// file that parses here also parses on install.
export function parseFrontmatter(text) {
  const parts = splitFrontmatter(text);
  if (!parts) throw new Error("missing YAML frontmatter (file must start with ---)");
  const data = YAML.parse(parts.yaml, { strict: true, uniqueKeys: true, prettyErrors: true });
  if (!data || typeof data !== "object" || Array.isArray(data)) throw new Error("frontmatter is not a mapping");
  // YAML 1.1 parsers (PyYAML and others) read unquoted yes/no/on/off as
  // booleans, which turns a metadata string into a non-string.
  const legacy = YAML.parse(parts.yaml, { version: "1.1", strict: false });
  return { data, legacy, body: parts.body };
}

export function loadDomains() {
  if (!existsSync(DOMAINS_FILE)) return {};
  return JSON.parse(readFileSync(DOMAINS_FILE, "utf8"));
}

// Every SKILL.md under skills/, at any depth. The check rejects any that are not
// exactly skills/<domain>/<skill>/SKILL.md.
export function findSkillFiles(dir = SKILLS_DIR) {
  const out = [];
  if (!existsSync(dir)) return out;
  for (const entry of readdirSync(dir)) {
    const p = join(dir, entry);
    if (statSync(p).isDirectory()) out.push(...findSkillFiles(p));
    else if (entry === "SKILL.md") out.push(p);
  }
  return out.sort();
}

export function loadSkills() {
  return findSkillFiles().map((file) => {
    const rel = relative(ROOT, file).split("\\").join("/");
    const segs = rel.split("/");
    const skill = { file, rel, dir: segs.slice(0, -1).join("/"), domain: segs[1], folder: segs[segs.length - 2], depthOk: segs.length === 4 };
    try {
      Object.assign(skill, parseFrontmatter(readFileSync(file, "utf8")));
    } catch (e) {
      skill.parseError = e.message;
    }
    return skill;
  });
}


export function compareSemver(a, b) {
  const pa = a.split(".").map(Number);
  const pb = b.split(".").map(Number);
  for (let i = 0; i < 3; i++) if (pa[i] !== pb[i]) return pa[i] - pb[i];
  return 0;
}

export function stripToSpec(data) {
  const out = {};
  for (const key of SPEC_FIELDS) if (key in data) out[key] = data[key];
  return out;
}
