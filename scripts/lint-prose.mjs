// House rule: no em-dash characters anywhere in the repo. The character is
// written as a char code so this file passes its own check.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ROOT } from "./lib.mjs";

const EM_DASH = String.fromCharCode(0x2014);
const TEXT = /\.(md|mjs|js|json|ya?ml|txt|sh|py)$/i;

const files = execFileSync("git", ["ls-files", "--cached", "--others", "--exclude-standard"], { cwd: ROOT, encoding: "utf8" })
  .split("\n")
  .filter((f) => f && TEXT.test(f));

const hits = [];
for (const f of files) {
  let text;
  try {
    text = readFileSync(join(ROOT, f), "utf8");
  } catch {
    continue; // deleted in the working tree
  }
  text.split("\n").forEach((line, i) => {
    if (line.includes(EM_DASH)) hits.push(`${f}:${i + 1}`);
  });
}

if (hits.length) {
  console.error("lint-prose: em-dash found (use a comma, colon, parentheses or a new sentence):\n" + hits.map((h) => `  - ${h}`).join("\n"));
  process.exit(1);
}
console.log(`lint-prose: ${files.length} file(s), no em-dashes`);
