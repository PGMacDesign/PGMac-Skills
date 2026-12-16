# Security

Skills run with the same permissions as the agent that loads them. A skill that runs a script can do anything that script can do on your machine.

## What this repo promises

- Every script a skill runs lives in that skill's folder and is named in its `SKILL.md`, along with what it installs and whether it uses the network.
- No hidden network calls, no `curl | sh` installers, no obfuscated code.
- CI scans every change for leaked secrets.

Read a skill before installing it, here or anywhere else.

## Reporting a problem

If you find a security issue in a skill or in this repo's tooling, email skills@pgmacdesign.com rather than opening a public issue. Include the skill name, version and what you found. I'll reply as soon as I can.
