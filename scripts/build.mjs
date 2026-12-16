// Writes the generated files. Run after adding or changing any skill.
import { writeFileSync, mkdirSync } from "node:fs";
import { dirname } from "node:path";
import { loadSkills } from "./lib.mjs";
import { README_FILE, MARKETPLACE_FILE, renderMarketplace, renderReadme } from "./generate.mjs";

const skills = loadSkills();
const broken = skills.filter((s) => s.parseError);
if (broken.length) {
  for (const s of broken) console.error(`${s.rel}: ${s.parseError}`);
  process.exit(1);
}

mkdirSync(dirname(MARKETPLACE_FILE), { recursive: true });
writeFileSync(MARKETPLACE_FILE, renderMarketplace(skills));
writeFileSync(README_FILE, renderReadme(skills));
console.log(`build: wrote marketplace.json and README tables for ${skills.length} skill(s)`);
