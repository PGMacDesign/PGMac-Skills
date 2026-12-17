// End-to-end proof that the hook tooling works, run by hand with `npm run smoke`.
// Needs the `claude` CLI on PATH. Uses no network.
//
// Copies the repo into a temporary folder, adds the fixture hook from
// scripts/fixtures/smoke-guard as hooks/smoke-guard, then:
//   1. builds, checks and runs the hook tests there,
//   2. validates the marketplace with `claude plugin validate --strict`,
//   3. installs `pgmac-all` into a throwaway Claude Code config folder
//      (CLAUDE_CONFIG_DIR), so your real setup is never touched,
//   4. asserts the hook plugin carries the hook and its companion skill, that
//      no domain plugin picked up the hook, and that the installed hook
//      command runs from the installed copy with ${CLAUDE_PLUGIN_ROOT} set.
// Pass --keep to leave the temporary folder for inspection. Pass --basic on the
// oldest supported CLI, which has no `validate --strict` or `plugin details`:
// it skips those two and still proves the install and the installed hook.
import { execFileSync, spawnSync } from "node:child_process";
import { cpSync, lstatSync, mkdtempSync, mkdirSync, readFileSync, readlinkSync, renameSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { ROOT, MARKETPLACE_NAME, ALL_PLUGIN, HOOKS_PLUGIN, HOOK_PLUGIN_PREFIX, loadSkills } from "./lib.mjs";

const HOOK = "smoke-guard";
const HOOK_PLUGIN = `${HOOK_PLUGIN_PREFIX}${HOOK}`;
const keep = process.argv.includes("--keep");
const basic = process.argv.includes("--basic");

const tmp = mkdtempSync(join(tmpdir(), "pgmac-smoke-"));
const repo = join(tmp, "repo");
const config = join(tmp, "config");
let failed = 0;

const step = (msg) => console.log(`smoke: ${msg}`);
const fail = (msg) => {
  failed++;
  console.error(`smoke: FAIL ${msg}`);
};
function run(cmd, args, opts = {}) {
  const r = spawnSync(cmd, args, { encoding: "utf8", cwd: repo, ...opts, env: { ...process.env, ...(opts.env ?? {}) } });
  if (r.status !== 0 && !opts.allowFail) throw new Error(`${cmd} ${args.join(" ")} exited ${r.status}\n${r.stdout}${r.stderr}`);
  return r;
}
const claude = (...args) => run("claude", ["plugin", ...args], { env: { CLAUDE_CONFIG_DIR: config } });

try {
  // A copy of exactly what git would publish, plus the fixture hook.
  // -z keeps paths unquoted, so files with non-ASCII names are copied too.
  const files = execFileSync("git", ["ls-files", "-z", "--cached", "--others", "--exclude-standard"], { cwd: ROOT, encoding: "utf8" })
    .split("\0")
    .filter(Boolean);
  for (const f of files) {
    // node_modules is linked below; a symlinked one escapes .gitignore's
    // `node_modules/` rule and would otherwise be listed here.
    if (f === "node_modules" || f.startsWith("node_modules/")) continue;
    const src = join(ROOT, f);
    let st;
    try {
      st = lstatSync(src);
    } catch {
      continue; // deleted in the working tree
    }
    mkdirSync(dirname(join(repo, f)), { recursive: true });
    if (st.isSymbolicLink()) symlinkSync(readlinkSync(src), join(repo, f));
    else cpSync(src, join(repo, f));
  }
  symlinkSync(join(ROOT, "node_modules"), join(repo, "node_modules"));
  const hookDir = join(repo, "hooks", HOOK);
  cpSync(join(ROOT, "scripts", "fixtures", HOOK), hookDir, { recursive: true });
  renameSync(join(hookDir, "skills", "smoke-companion", "SKILL.fixture.md"), join(hookDir, "skills", "smoke-companion", "SKILL.md"));
  // Pair the fixture with whichever domain skill sorts first, so renaming a
  // real skill never breaks the smoke test.
  const pairedSkill = loadSkills().map((s) => s.data?.name).filter(Boolean).sort()[0];
  const fixtureMeta = JSON.parse(readFileSync(join(hookDir, "hook.json"), "utf8"));
  fixtureMeta["pairs-with"] = pairedSkill;
  writeFileSync(join(hookDir, "hook.json"), JSON.stringify(fixtureMeta, null, 2) + "\n");
  step(`copied ${files.length} files and the fixture hook to ${repo}`);

  run("node", ["scripts/build.mjs"]);
  run("node", ["scripts/check.mjs"]);
  run("python3", ["scripts/run-hook-tests.py"]);
  step("build, check and hook tests pass with the fixture hook");

  const marketplace = JSON.parse(readFileSync(join(repo, ".claude-plugin", "marketplace.json"), "utf8"));
  const byName = Object.fromEntries(marketplace.plugins.map((p) => [p.name, p]));
  const fixtureHooks = JSON.parse(readFileSync(join(hookDir, "hooks.json"), "utf8")).hooks;
  if (JSON.stringify(byName[HOOK_PLUGIN]?.hooks) !== JSON.stringify(fixtureHooks)) fail(`${HOOK_PLUGIN} does not carry its hooks.json inline`);
  if (!byName[ALL_PLUGIN]?.dependencies?.includes(HOOK_PLUGIN)) fail(`${ALL_PLUGIN} does not depend on ${HOOK_PLUGIN}`);
  // Real hooks may exist alongside the fixture: the bundles must cover all of them.
  const hookPlugins = marketplace.plugins.filter((p) => p.hooks).map((p) => p.name).sort();
  if (!hookPlugins.includes(HOOK_PLUGIN)) fail(`${HOOK_PLUGIN} is missing from the marketplace`);
  if (JSON.stringify([...(byName[HOOKS_PLUGIN]?.dependencies ?? [])].sort()) !== JSON.stringify(hookPlugins))
    fail(`${HOOKS_PLUGIN} should depend on exactly the hook plugins: ${hookPlugins.join(", ")}`);
  for (const name of hookPlugins) if (!byName[ALL_PLUGIN]?.dependencies?.includes(name)) fail(`${ALL_PLUGIN} does not depend on ${name}`);
  const readme = readFileSync(join(repo, "README.md"), "utf8");
  if (!readme.includes(`Pairs with the [\`${HOOK_PLUGIN}\`]`)) fail("README skill row lacks the cross-link to the hook");
  if (!readme.includes(`Pairs with the [\`${pairedSkill}\`]`)) fail("README hook row lacks the cross-link to the skill");

  if (!basic) {
    run("claude", ["plugin", "validate", ".", "--strict"]);
    step("claude plugin validate --strict passes");
  }

  mkdirSync(config);
  claude("marketplace", "add", repo);
  const install = claude("install", `${ALL_PLUGIN}@${MARKETPLACE_NAME}`);
  step(`installed ${ALL_PLUGIN}: ${install.stdout.trim().split("\n").pop()}`);

  const installed = JSON.parse(claude("list", "--json").stdout);
  const entries = Array.isArray(installed) ? installed : installed.plugins ?? [];
  const findPlugin = (name) => entries.find((p) => String(p.id ?? p.name ?? "").startsWith(`${name}@`) || p.name === name);
  const expected = [...marketplace.plugins.map((p) => p.name)].filter((n) => n !== HOOKS_PLUGIN);
  for (const name of expected) if (!findPlugin(name)) fail(`${name} was not installed by ${ALL_PLUGIN}`);

  if (!basic) {
    // Liveness: the hook plugin carries the hook and its companion skill.
    // Matched against the inventory lines (for example "Hooks (1)  PreToolUse"),
    // not loose words, because the plugin's own name contains "hook".
    const hookDetails = claude("details", `${HOOK_PLUGIN}@${MARKETPLACE_NAME}`).stdout;
    if (!/^\s*Hooks \(1\)\s+PreToolUse\b/m.test(hookDetails)) fail(`${HOOK_PLUGIN} does not list its PreToolUse hook:\n${hookDetails}`);
    if (!/^\s*Skills \(1\)\s+smoke-companion\b/m.test(hookDetails)) fail(`${HOOK_PLUGIN} does not list its companion skill:\n${hookDetails}`);
    // Safety: no other plugin picked up the fixture's companion skill, and no
    // plugin without its own hooks (domains, bundles) carries any hook.
    for (const p of marketplace.plugins.filter((p) => p.name !== HOOK_PLUGIN && p.name !== HOOKS_PLUGIN)) {
      const d = claude("details", `${p.name}@${MARKETPLACE_NAME}`).stdout;
      if (d.includes("smoke-companion")) fail(`${p.name} picked up the fixture's companion skill:\n${d}`);
      if (!p.hooks && !/^\s*Hooks \(0\)\s*$/m.test(d)) fail(`${p.name} carries hooks it should not:\n${d}`);
    }
    step("hook plugin carries its hook and companion skill; domain plugins carry neither");
  }

  // The installed hook runs from the installed copy, through ${CLAUDE_PLUGIN_ROOT}.
  const hookEntry = findPlugin(HOOK_PLUGIN);
  const root = hookEntry?.installPath;
  if (!root) fail(`cannot find ${HOOK_PLUGIN}'s install path in \`claude plugin list --json\`: ${JSON.stringify(hookEntry)}`);
  else {
    const hooksJson = JSON.parse(readFileSync(join(root, "hooks", HOOK, "hooks.json"), "utf8"));
    const command = hooksJson.hooks.PreToolUse[0].hooks[0].command;
    const fire = (cmd) =>
      run("/bin/sh", ["-c", command], {
        cwd: tmp,
        allowFail: true,
        env: { CLAUDE_PLUGIN_ROOT: root },
        input: JSON.stringify({ hook_event_name: "PreToolUse", tool_name: "Bash", tool_input: { command: cmd } }),
      });
    const denied = fire("echo smoke-deny");
    if (!denied.stdout.includes('"deny"')) fail(`installed hook did not deny: exit ${denied.status} ${denied.stdout}${denied.stderr}`);
    const allowed = fire("echo hello");
    if (allowed.status !== 0 || allowed.stdout.trim()) fail(`installed hook did not allow: exit ${allowed.status} ${allowed.stdout}${allowed.stderr}`);
    step(`installed hook denies and allows from ${root}`);
  }
} catch (e) {
  fail(e.message);
} finally {
  if (keep) step(`kept ${tmp}`);
  else rmSync(tmp, { recursive: true, force: true });
}

if (failed) {
  console.error(`smoke: ${failed} failure(s)`);
  process.exit(1);
}
console.log("smoke: all good");
