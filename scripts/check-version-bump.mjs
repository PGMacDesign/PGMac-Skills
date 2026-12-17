// Fails if a skill folder changed since <base> without a metadata.version bump,
// or a hook folder changed without a version bump in its hook.json.
// Usage: node scripts/check-version-bump.mjs <base-ref>
// CI passes the PR base branch, or the pre-push commit on main. With no base
// (first push, local run without an argument) there is nothing to compare.
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { ROOT, SEMVER, parseFrontmatter, compareSemver } from "./lib.mjs";

const git = (...args) => execFileSync("git", args, { cwd: ROOT, encoding: "utf8" }).trim();

const base = process.argv[2] || process.env.BASE_REF || "";
if (!base || /^0+$/.test(base)) {
  console.log("check-version-bump: no base commit to compare against, skipping");
  process.exit(0);
}

let mergeBase;
try {
  mergeBase = git("merge-base", base, "HEAD");
} catch {
  console.error(`check-version-bump: cannot find a merge base for "${base}" (CI needs fetch-depth: 0)`);
  process.exit(1);
}

// -z keeps paths unquoted, so a non-ASCII file name still starts with its folder.
const changed = git("diff", "--name-only", "-z", "--no-renames", `${mergeBase}`, "HEAD", "--", "skills/", "hooks/").split("\0").filter(Boolean);
// --no-renames lists both sides of a move, so the folder a file left is checked too.
const parts = changed.map((p) => p.split("/"));
// Domain skills (skills/<domain>/<skill>/...) and a hook's companion skills
// (hooks/<hook>/skills/<skill>/...) carry metadata.version in SKILL.md.
const skillDirs = [
  ...new Set([
    ...parts.filter((s) => s[0] === "skills" && s.length >= 4).map((s) => s.slice(0, 3).join("/")),
    ...parts.filter((s) => s[0] === "hooks" && s[2] === "skills" && s.length >= 5).map((s) => s.slice(0, 4).join("/")),
  ]),
];
// Any change in a hook folder, its companion skills included, bumps hook.json.
const hookDirs = [...new Set(parts.filter((s) => s[0] === "hooks" && s.length >= 3).map((s) => s.slice(0, 2).join("/")))];

const errors = [];
function compare(dir, file, readVersion, field) {
  if (!existsSync(join(ROOT, file))) return; // deleted
  let before;
  try {
    before = git("show", `${mergeBase}:${file}`);
  } catch {
    return; // new
  }
  try {
    const oldV = String(readVersion(before) ?? "");
    const newV = String(readVersion(readFileSync(join(ROOT, file), "utf8")) ?? "");
    if (!SEMVER.test(oldV) || !SEMVER.test(newV)) return; // check.mjs reports malformed versions
    if (compareSemver(newV, oldV) <= 0) errors.push(`${dir}: changed but ${field} is still ${newV} (was ${oldV}), bump it`);
  } catch (e) {
    errors.push(`${dir}: ${e.message}`);
  }
}

for (const dir of skillDirs) compare(dir, `${dir}/SKILL.md`, (t) => parseFrontmatter(t).data?.metadata?.version, "metadata.version");
for (const dir of hookDirs) compare(dir, `${dir}/hook.json`, (t) => JSON.parse(t).version, "hook.json version");

if (errors.length) {
  console.error("check-version-bump:\n" + errors.map((e) => `  - ${e}`).join("\n"));
  process.exit(1);
}
console.log(`check-version-bump: ${skillDirs.length} changed skill(s) and ${hookDirs.length} changed hook(s) since ${base}, versions OK`);
