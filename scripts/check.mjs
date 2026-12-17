// Validates every skill, every hook and the generated files. Exits 1 on any problem.
import { readFileSync, existsSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import {
  ROOT,
  SKILLS_DIR,
  HOOKS_DIR,
  RESERVED_DOMAINS,
  SPEC_FIELDS,
  CLAUDE_CODE_FIELDS,
  STATUSES,
  CLAUDE_APP_VALUES,
  SEMVER,
  NAME_RE,
  loadDomains,
  stripToSpec,
  DESCRIPTION_MAX,
  LISTING_MAX,
} from "./lib.mjs";
import { README_FILE, MARKETPLACE_FILE, loadRepo, renderMarketplace, renderReadme } from "./generate.mjs";

const errors = [];
const fail = (where, msg) => errors.push(`${where}: ${msg}`);

const domains = loadDomains();
const repo = loadRepo();
const { skills, companions, hooks } = repo;

// Domains: every folder under skills/ is declared, every declared domain has a folder.
const folders = existsSync(SKILLS_DIR) ? readdirSync(SKILLS_DIR).filter((f) => statSync(join(SKILLS_DIR, f)).isDirectory()) : [];
for (const f of folders) if (!(f in domains)) fail(`skills/${f}`, "domain folder is not declared in skills/domains.json");
for (const [key, d] of Object.entries(domains)) {
  if (!folders.includes(key)) fail("skills/domains.json", `domain "${key}" has no folder (create a domain only when its first skill lands)`);
  if (!NAME_RE.test(key)) fail("skills/domains.json", `domain "${key}" must be lowercase kebab-case`);
  if (RESERVED_DOMAINS.includes(key) || key.startsWith("hook-"))
    fail("skills/domains.json", `domain "${key}" would collide with a generated bundle or a hook plugin (reserved: ${RESERVED_DOMAINS.join(", ")}, and any name starting with "hook-")`);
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
function checkSkill(s, depthRule) {
  const where = s.rel;
  if (!s.depthOk) {
    fail(where, depthRule);
    return;
  }
  if (s.parseError) {
    fail(where, `frontmatter does not parse: ${s.parseError}`);
    return;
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

for (const s of skills) checkSkill(s, "skills must live at skills/<domain>/<skill>/SKILL.md");
for (const s of companions) {
  checkSkill(s, "a hook's companion skills must live at hooks/<hook>/skills/<skill>/SKILL.md");
  // Hooks are Claude Code only, so a skill that ships inside a hook plugin is too.
  if (s.data && s.data.metadata?.["claude-app"] !== "no") fail(s.rel, 'a companion skill ships only in its hook plugin, so metadata.claude-app must be "no"');
}

// Hooks.
const HOOK_META_FIELDS = ["title", "description", "version", "status", "license", "pairs-with", "requires", "credits"];
if (existsSync(HOOKS_DIR)) {
  for (const f of readdirSync(HOOKS_DIR)) {
    if (statSync(join(HOOKS_DIR, f)).isDirectory() || f === ".DS_Store") continue; // Finder litter is gitignored
    // Every plugin uses the repo root as its source and Claude Code loads
    // ./hooks/hooks.json by default, so a file here would load into every plugin.
    fail(`hooks/${f}`, "only hook folders belong directly in hooks/ (a hooks/hooks.json here would load into every plugin)");
  }
}

function walk(dir) {
  return readdirSync(dir).flatMap((f) => {
    const p = join(dir, f);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
}

for (const h of hooks) {
  const where = h.dir;
  const abs = join(ROOT, h.dir);
  if (h.name.length > 64 || !NAME_RE.test(h.name)) fail(where, `hook folder "${h.name}" must be 1-64 chars of lowercase letters, digits and single hyphens`);
  if (/anthropic|claude/.test(h.name)) fail(where, `hook name "${h.name}" must not contain "anthropic" or "claude"`);
  if (h.parseError) fail(`${where}/hook.json`, h.parseError);
  else {
    const m = h.meta;
    if (!m || typeof m !== "object" || Array.isArray(m)) fail(`${where}/hook.json`, "must be a JSON object");
    else {
      for (const key of Object.keys(m)) if (!HOOK_META_FIELDS.includes(key)) fail(`${where}/hook.json`, `unknown field "${key}" (allowed: ${HOOK_META_FIELDS.join(", ")})`);
      if (typeof m.title !== "string" || !m.title.trim()) fail(`${where}/hook.json`, "title is required");
      if (typeof m.description !== "string" || !m.description.trim()) fail(`${where}/hook.json`, "description is required");
      else {
        if (m.description.length > DESCRIPTION_MAX) fail(`${where}/hook.json`, `description is ${m.description.length} chars (max ${DESCRIPTION_MAX}, same as skills)`);
        if (/<\/?[a-zA-Z][^>]*>/.test(m.description)) fail(`${where}/hook.json`, "description must not contain XML or HTML tags");
      }
      if (typeof m.version !== "string" || !SEMVER.test(m.version)) fail(`${where}/hook.json`, 'version must be a semver string like "0.1.0"');
      if (!STATUSES.includes(m.status)) fail(`${where}/hook.json`, `status must be one of: ${STATUSES.join(", ")}`);
      if (m.license !== "MIT") fail(`${where}/hook.json`, 'license must be "MIT"');
      if (m.credits !== undefined && (typeof m.credits !== "string" || !m.credits.trim())) fail(`${where}/hook.json`, "credits must be a non-empty string");
      if (m["pairs-with"] !== undefined && !skills.some((s) => s.data?.name === m["pairs-with"]))
        fail(`${where}/hook.json`, `pairs-with "${m["pairs-with"]}" is not a skill under skills/`);
      if (m.requires !== undefined) {
        if (!Array.isArray(m.requires) || !m.requires.length) fail(`${where}/hook.json`, "requires must be a non-empty array of skill names");
        else
          for (const r of m.requires)
            if (!skills.some((s) => s.data?.name === r)) fail(`${where}/hook.json`, `requires "${r}" is not a skill under skills/`);
      }
    }
  }

  if (!existsSync(join(abs, "README.md"))) fail(where, "README.md is required (what the hook does, why, and how to turn it off)");

  // hooks.json: the hook config, copied inline into the hook's marketplace entry.
  if (h.configError) fail(where, h.configError);
  else {
    const events = h.config?.hooks;
    if (!events || typeof events !== "object" || Array.isArray(events) || !Object.keys(events).length)
      fail(`${where}/hooks.json`, 'needs a top-level "hooks" object keyed by event name');
    else {
      // Commands must run the hook's own files, through the plugin root, so the
      // plugin works wherever Claude Code installs it.
      const own = "${CLAUDE_PLUGIN_ROOT}/" + h.dir + "/";
      for (const [event, groups] of Object.entries(events)) {
        if (!Array.isArray(groups)) {
          fail(`${where}/hooks.json`, `hooks.${event} must be an array`);
          continue;
        }
        for (const g of groups) {
          if (!g || typeof g !== "object" || !Array.isArray(g.hooks)) {
            fail(`${where}/hooks.json`, `each group in hooks.${event} needs a "hooks" array`);
            continue;
          }
          // Newer CLIs read "Bash, Read" as a list of names; the oldest
          // supported CLI reads it as a regex that never fires. "|" works on both.
          if (typeof g.matcher === "string" && /^[A-Za-z0-9_|, -]+$/.test(g.matcher) && /[,\s]/.test(g.matcher))
            fail(`${where}/hooks.json`, `hooks.${event} matcher "${g.matcher}" separates names with a comma or space, which older Claude Code versions never match; use "|"`);
          for (const cmd of g.hooks) {
            if (cmd?.type !== "command") continue;
            const text = String(cmd.command ?? "");
            // Every plugin-root path in the command must be this hook's own file,
            // and that file must exist: a missing script makes python3 exit 2,
            // which Claude Code treats as a block on every matching call.
            const refs = [...text.matchAll(/\$\{CLAUDE_PLUGIN_ROOT\}\/([^\s"'`;|&)]*)/g)].map((m) => m[1]);
            // Unquoted, an install path with a space splits the argument and the
            // missing-script exit 2 blocks every call.
            if (/(^|[^"])\$\{CLAUDE_PLUGIN_ROOT\}/.test(text))
              fail(`${where}/hooks.json`, `hooks.${event} command must put each \${CLAUDE_PLUGIN_ROOT} path in double quotes`);
            if (!refs.length) fail(`${where}/hooks.json`, `hooks.${event} command must run a file under "${own}"`);
            for (const ref of refs) {
              if (!("${CLAUDE_PLUGIN_ROOT}/" + ref).startsWith(own) || ref.split("/").includes(".."))
                fail(`${where}/hooks.json`, `hooks.${event} command reaches "${ref}", outside "${own}"`);
              else if (!existsSync(join(ROOT, ref)) || !statSync(join(ROOT, ref)).isFile())
                fail(`${where}/hooks.json`, `hooks.${event} command runs "${ref}", which does not exist`);
            }
          }
        }
      }
    }
  }

  // Tests: JSON cases or Python unittest files, run by scripts/run-hook-tests.py.
  const testsDir = join(abs, "tests");
  // JSON cases may sit in subfolders; unittest discovery only reads the top of tests/.
  const tests = existsSync(testsDir)
    ? [...walk(testsDir).filter((p) => /\.json$/.test(p)), ...readdirSync(testsDir).filter((f) => /^test_.*\.py$/.test(f))]
    : [];
  if (!tests.length) fail(where, "tests/ needs at least one case (*.json) or unittest file (test_*.py directly in tests/)");
}

// Generated files must match what `npm run build` would write.
try {
  const marketplace = existsSync(MARKETPLACE_FILE) ? readFileSync(MARKETPLACE_FILE, "utf8") : "";
  if (marketplace !== renderMarketplace(repo)) fail(".claude-plugin/marketplace.json", "out of date, run `npm run build`");
  if (readFileSync(README_FILE, "utf8") !== renderReadme(repo)) fail("README.md", "skill or hook tables are out of date, run `npm run build`");
} catch (e) {
  fail("generated files", e.message);
}

if (errors.length) {
  console.error(`check: ${errors.length} problem(s)\n` + errors.map((e) => `  - ${e}`).join("\n"));
  process.exit(1);
}
console.log(`check: ${skills.length} skill(s) in ${Object.keys(domains).length} domain(s), ${hooks.length} hook(s), all good`);
