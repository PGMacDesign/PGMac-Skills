// Validates every skill and the generated files. Exits 1 on any problem.
import { readFileSync, existsSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import {
  SKILLS_DIR,
  SPEC_FIELDS,
  CLAUDE_CODE_FIELDS,
  STATUSES,
  CLAUDE_APP_VALUES,
  SEMVER,
  NAME_RE,
  loadDomains,
  loadSkills,
  stripToSpec,
  DESCRIPTION_MAX,
  LISTING_MAX,
} from "./lib.mjs";
import { README_FILE, MARKETPLACE_FILE, renderMarketplace, renderReadme } from "./generate.mjs";

const errors = [];
const fail = (where, msg) => errors.push(`${where}: ${msg}`);

const domains = loadDomains();
const skills = loadSkills();

// Domains: every folder under skills/ is declared, every declared domain has a folder.
const folders = existsSync(SKILLS_DIR) ? readdirSync(SKILLS_DIR).filter((f) => statSync(join(SKILLS_DIR, f)).isDirectory()) : [];
for (const f of folders) if (!(f in domains)) fail(`skills/${f}`, "domain folder is not declared in skills/domains.json");
for (const [key, d] of Object.entries(domains)) {
  if (!folders.includes(key)) fail("skills/domains.json", `domain "${key}" has no folder (create a domain only when its first skill lands)`);
  if (!NAME_RE.test(key)) fail("skills/domains.json", `domain "${key}" must be lowercase kebab-case`);
  if (!d || typeof d.title !== "string" || typeof d.description !== "string") fail("skills/domains.json", `domain "${key}" needs a string "title" and "description"`);
}

// Spec-valid frontmatter: the shape that must survive into Claude app ZIPs.
function checkSpec(where, data) {
  for (const key of Object.keys(data)) if (!SPEC_FIELDS.includes(key)) fail(where, `stripped frontmatter still has non-spec field "${key}"`);
  const m = data.metadata;
  if (m !== undefined) {
    if (!m || typeof m !== "object" || Array.isArray(m)) fail(where, "metadata must be a mapping");
    else for (const [k, v] of Object.entries(m)) if (typeof v !== "string") fail(where, `metadata.${k} must be a quoted string (the spec allows string values only)`);
  }
  if (data.compatibility !== undefined && (typeof data.compatibility !== "string" || data.compatibility.length > 500)) fail(where, "compatibility must be a string of at most 500 characters");
}

const seen = new Map();
for (const s of skills) {
  const where = s.rel;
  if (!s.depthOk) {
    fail(where, "skills must live at skills/<domain>/<skill>/SKILL.md");
    continue;
  }
  if (s.parseError) {
    fail(where, `frontmatter does not parse: ${s.parseError}`);
    continue;
  }
  const d = s.data;

  for (const key of Object.keys(d)) {
    if (!SPEC_FIELDS.includes(key) && !CLAUDE_CODE_FIELDS.includes(key)) fail(where, `unknown frontmatter field "${key}" (add it to CLAUDE_CODE_FIELDS in scripts/lib.mjs if it is a real Claude Code field)`);
  }

  // name
  if (typeof d.name !== "string" || !d.name) fail(where, "name is required");
  else {
    if (d.name.length > 64 || !NAME_RE.test(d.name)) fail(where, `name "${d.name}" must be 1-64 chars of lowercase letters, digits and single hyphens`);
    if (d.name !== s.folder) fail(where, `name "${d.name}" must match its folder "${s.folder}"`);
    if (/anthropic|claude/.test(d.name)) fail(where, `name "${d.name}" must not contain "anthropic" or "claude"`);
    if (seen.has(d.name)) fail(where, `name "${d.name}" is already used by ${seen.get(d.name)} (installers flatten folders, so names must be unique repo-wide)`);
    seen.set(d.name, where);
  }

  // description
  if (typeof d.description !== "string" || !d.description.trim()) fail(where, "description is required");
  else {
    // The Claude app caps description at 200 characters. Trigger detail goes in when_to_use.
    if (d.description.length > DESCRIPTION_MAX) fail(where, `description is ${d.description.length} chars (max ${DESCRIPTION_MAX} for the Claude app); move trigger detail into when_to_use`);
    if (/<\/?[a-zA-Z][^>]*>/.test(d.description)) fail(where, "description must not contain XML or HTML tags");
  }

  if (d.when_to_use !== undefined) {
    if (typeof d.when_to_use !== "string" || !d.when_to_use.trim()) fail(where, "when_to_use must be a non-empty string");
    else if (d.description && d.description.length + d.when_to_use.length > LISTING_MAX)
      fail(where, `description + when_to_use is ${d.description.length + d.when_to_use.length} chars; Claude Code truncates the listing at ${LISTING_MAX}`);
  }

  if (d.license !== "MIT") fail(where, 'license must be "MIT"');

  // metadata
  const m = d.metadata && typeof d.metadata === "object" ? d.metadata : {};
  if (!d.metadata) fail(where, "metadata is required (version, status, claude-app)");
  if (!SEMVER.test(String(m.version ?? ""))) fail(where, 'metadata.version must be a quoted semver string like "0.1.0"');
  if (!STATUSES.includes(m.status)) fail(where, `metadata.status must be one of: ${STATUSES.join(", ")}`);
  if (!CLAUDE_APP_VALUES.includes(m["claude-app"])) fail(where, `metadata.claude-app must be one of: ${CLAUDE_APP_VALUES.join(", ")}`);
  if (d["disable-model-invocation"] === true && !(typeof m["manual-only-reason"] === "string" && m["manual-only-reason"].trim()))
    fail(where, "disable-model-invocation: true needs a metadata.manual-only-reason explaining why");

  const legacyMeta = s.legacy?.metadata;
  if (legacyMeta && typeof legacyMeta === "object")
    for (const [k, v] of Object.entries(legacyMeta)) if (typeof v !== "string") fail(where, `metadata.${k} must be quoted (YAML 1.1 parsers read it as ${typeof v})`);

  checkSpec(`${where} (Claude app ZIP)`, stripToSpec(d));
}

// Generated files must match what `npm run build` would write.
try {
  const marketplace = existsSync(MARKETPLACE_FILE) ? readFileSync(MARKETPLACE_FILE, "utf8") : "";
  if (marketplace !== renderMarketplace(skills)) fail(".claude-plugin/marketplace.json", "out of date, run `npm run build`");
  if (readFileSync(README_FILE, "utf8") !== renderReadme(skills)) fail("README.md", "skill tables are out of date, run `npm run build`");
} catch (e) {
  fail("generated files", e.message);
}

if (errors.length) {
  console.error(`check: ${errors.length} problem(s)\n` + errors.map((e) => `  - ${e}`).join("\n"));
  process.exit(1);
}
console.log(`check: ${skills.length} skill(s) in ${Object.keys(domains).length} domain(s), all good`);
