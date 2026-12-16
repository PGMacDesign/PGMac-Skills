// Builds dist/<skill>.zip for every skill, for upload to the Claude app.
// Each ZIP holds one top-level folder named after the skill. Its SKILL.md keeps
// only spec frontmatter (the app rejects other fields) and gains
// metadata.commit, the last commit that touched the skill folder. That SHA is
// stamped here, never committed, because a file cannot contain its own commit.
// Also writes dist/release-notes.md.
import { execFileSync } from "node:child_process";
import { cpSync, mkdirSync, rmSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import YAML from "yaml";
import { ROOT, loadSkills, stripToSpec } from "./lib.mjs";

const DIST = join(ROOT, "dist");
const STAGE = join(DIST, "stage");
const git = (...args) => execFileSync("git", args, { cwd: ROOT, encoding: "utf8" }).trim();

const skills = loadSkills();
const broken = skills.filter((s) => s.parseError || !s.depthOk);
if (broken.length) {
  console.error("build-zips: run `npm run check` first, some skills are invalid");
  process.exit(1);
}

rmSync(DIST, { recursive: true, force: true });
mkdirSync(STAGE, { recursive: true });

const notes = [];
for (const s of skills) {
  const name = s.data.name;
  const commit = git("log", "-1", "--format=%h", "--", s.dir) || "uncommitted";
  const out = join(STAGE, name);
  // Ship only source: local caches (bytecode, Finder files) never go in a ZIP.
  cpSync(join(ROOT, s.dir), out, { recursive: true, filter: (src) => !/(__pycache__|\.pyc$|\.DS_Store$)/.test(src) });

  const spec = stripToSpec(s.data);
  spec.metadata = { ...(spec.metadata ?? {}), commit };
  const frontmatter = YAML.stringify(spec, { lineWidth: 0, defaultStringType: "QUOTE_DOUBLE", defaultKeyType: "PLAIN" }).trimEnd();
  writeFileSync(join(out, "SKILL.md"), `---\n${frontmatter}\n---\n${s.body}`);

  execFileSync("zip", ["-qrX", join(DIST, `${name}.zip`), name], { cwd: STAGE });
  notes.push(`| \`${name}\` | ${s.data.metadata.version} | ${s.data.metadata.status} | ${commit} | ${s.data.metadata["claude-app"]} |`);
}
rmSync(STAGE, { recursive: true, force: true });

const body = notes.length
  ? ["Download a skill's ZIP below to add it to the Claude app. Claude Code users: install through the plugin marketplace instead.", "", "| Skill | Version | Status | Commit | Claude app |", "| --- | --- | --- | --- | --- |", ...notes].join("\n")
  : "No skills yet.";
writeFileSync(join(DIST, "release-notes.md"), body + "\n");
console.log(`build-zips: ${notes.length} ZIP(s) in dist/`);
