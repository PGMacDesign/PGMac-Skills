// Writes the generated files. Run after adding or changing any skill or hook.
import { writeFileSync, mkdirSync } from "node:fs";
import { dirname } from "node:path";
import { README_FILE, MARKETPLACE_FILE, loadRepo, renderMarketplace, renderReadme } from "./generate.mjs";

const repo = loadRepo();
const broken = [...repo.skills, ...repo.companions].filter((s) => s.parseError).map((s) => `${s.rel}: ${s.parseError}`);
broken.push(...repo.hooks.flatMap((h) => [h.parseError, h.configError].filter(Boolean).map((e) => `${h.dir}: ${e}`)));
if (broken.length) {
  for (const b of broken) console.error(b);
  process.exit(1);
}

mkdirSync(dirname(MARKETPLACE_FILE), { recursive: true });
writeFileSync(MARKETPLACE_FILE, renderMarketplace(repo));
writeFileSync(README_FILE, renderReadme(repo));
console.log(`build: wrote marketplace.json and README tables for ${repo.skills.length} skill(s) and ${repo.hooks.length} hook(s)`);
