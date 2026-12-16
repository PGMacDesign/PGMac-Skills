// Fails if a skill folder changed since <base> without a metadata.version bump.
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

const changed = git("diff", "--name-only", `${mergeBase}`, "HEAD", "--", "skills/").split("\n").filter(Boolean);
const skillDirs = [...new Set(changed.map((p) => p.split("/")).filter((s) => s.length >= 4).map((s) => s.slice(0, 3).join("/")))];

const errors = [];
for (const dir of skillDirs) {
  const file = `${dir}/SKILL.md`;
  if (!existsSync(join(ROOT, file))) continue; // skill deleted
  let before;
  try {
    before = git("show", `${mergeBase}:${file}`);
  } catch {
    continue; // new skill
  }
  try {
    const oldV = String(parseFrontmatter(before).data?.metadata?.version ?? "");
    const newV = String(parseFrontmatter(readFileSync(join(ROOT, file), "utf8")).data?.metadata?.version ?? "");
    if (!SEMVER.test(oldV) || !SEMVER.test(newV)) continue; // check.mjs reports malformed versions
    if (compareSemver(newV, oldV) <= 0) errors.push(`${dir}: changed but metadata.version is still ${newV} (was ${oldV}), bump it`);
  } catch (e) {
    errors.push(`${dir}: ${e.message}`);
  }
}

if (errors.length) {
  console.error("check-version-bump:\n" + errors.map((e) => `  - ${e}`).join("\n"));
  process.exit(1);
}
console.log(`check-version-bump: ${skillDirs.length} changed skill(s) since ${base}, versions OK`);
