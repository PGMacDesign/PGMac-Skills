// Repo-wide text checks on every tracked or new text file (binary files are
// skipped by sniffing for NUL bytes, so new file types are covered by default):
// - no em-dash characters (house style)
// - no absolute home-directory paths, which leak a username and machine layout
// Patterns are built from pieces so this file passes its own checks.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ROOT } from "./lib.mjs";

const RULES = [
  { label: "em-dash (use a comma, colon, parentheses or a new sentence)", re: new RegExp(String.fromCharCode(0x2014)) },
  { label: "absolute home-directory path (use ~ or a relative path)", re: new RegExp("(^|[^A-Za-z0-9._~/-])/(" + "Users|home" + ")/[A-Za-z0-9._-]+") },
  { label: "Windows home-directory path", re: new RegExp("[A-Za-z]:\\\\" + "Users" + "\\\\[A-Za-z0-9._-]+", "i") },
];

const files = execFileSync("git", ["ls-files", "--cached", "--others", "--exclude-standard"], { cwd: ROOT, encoding: "utf8" })
  .split("\n")
  .filter(Boolean);

const hits = [];
let scanned = 0;
for (const f of files) {
  let buf;
  try {
    buf = readFileSync(join(ROOT, f));
  } catch {
    continue; // deleted in the working tree
  }
  if (buf.subarray(0, 8000).includes(0)) continue; // binary
  scanned++;
  buf
    .toString("utf8")
    .split("\n")
    .forEach((line, i) => {
      for (const rule of RULES) if (rule.re.test(line)) hits.push(`${f}:${i + 1}: ${rule.label}`);
    });
}

if (hits.length) {
  console.error("lint-prose:\n" + hits.map((h) => `  - ${h}`).join("\n"));
  process.exit(1);
}
console.log(`lint-prose: ${scanned} text file(s) clean`);
