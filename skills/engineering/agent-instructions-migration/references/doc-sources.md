# Doc sources and the fetch procedure

Only docs fetched this run are cited on a card. Guidance reverses between releases, so this file says where to look and how to read, never what the docs conclude or which model is current. There is no fallback table: a stored table mislabels the current model the day a new one ships.

## Contents

- [How to fetch](#how-to-fetch)
- [What to fetch, every run](#what-to-fetch-every-run)
- [What to extract](#what-to-extract)
- [When a fetch fails](#when-a-fetch-fails)
- [Reading traps](#reading-traps)

## How to fetch

`curl -sL <url>.md -o <scratchpad>/<name>.md`, all in parallel, then quote from the saved files. Avoid fetch tools that return a model's summary instead of the page: a card's credibility rests on a verbatim quote. A fetch counts only if it returned 200, the content type is markdown, and the body is not HTML (check the first bytes). Record every URL and its result for the report header. These are the only network calls the skill makes, and they go to public documentation pages.

## What to fetch, every run

1. **The hub.**
   `https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices.md`
   It lists the current models and links each per-model guide. Take the links from it rather than constructing slugs, so a naming change does not silently 404.

2. **The guide chain, for each family the owner uses.** Per-model guides are often written as deltas: many open with a "Differences from <previous model>" section and say the predecessor's patterns remain a reasonable starting point. So a file written for model A and run on model D needs the guides for B, C and D, not just D. Build each family's chain from the hub's guide table; where a row names no predecessor, take the next-older guide of that family.
   - Families come from the session model, the file itself (a heading or rule scoped to one model or family, a subagent `model:` override) and any `model` key in settings. One family per session model misses rules scoped to another family.
   - The file's era comes from Step 1's dating. If its era guide is no longer on the hub, start at the oldest guide listed and say so in the header.

3. **`https://code.claude.com/docs/en/best-practices.md`.** Claude Code's own instruction-file guidance: what you can stop writing, deterministic versus non-deterministic instructions (hooks, deny rules, managed settings), and when a procedure belongs in a skill.

4. **`https://code.claude.com/docs/en/memory.md`.** How to write effective instructions, the size targets (lines per file, characters per context window), what `/doctor prompt-audit` covers if it exists, and which files load at session start.

**Per-model migration pages**, where the hub or models index links them, are mostly API request changes. Use them only to confirm a model's predecessor, not as a source of instruction-file findings.

## What to extract

Only what an instruction file can change, each quote tagged with the model it names. Treat a technique that names a model as measured on that model, so a quote about model X is evidence for X only.

- Delegation and subagent posture, including any cap. A cap that exists as a setting or env var belongs in enforcement, not prose.
- Effort and thinking defaults, and what the guide says about phrases like "think hard".
- Verification: what the guide says to add or remove, and for which model.
- Length and narration: conversational length, files written to disk, progress updates, correction narration.
- Absolutes and caution: how the model reads "never", and what it says about accumulated cautions.
- Frontend and design defaults the model falls back to.
- Anything the guide says to remove from carried-over prompts, and every behavior it says needs explicit prompting (with its snippet). These feed Steps 4 and 5.
- Safeguard and refusal-category sections. A skill that asks the model to echo or explain its reasoning as response text can trip a refusal category on some models; this matters most for SKILL.md audits.

Skip anything only a harness or API author can act on (request parameters, `stop_reason` handling, thinking display, turn-scoped system messages, crop tools). Those go in the report's "Not checked" row as not applicable.

## When a fetch fails

A failed fetch makes the run partial. Name the URL in the header, and do not run the checks that depended on it: if a family's chain is incomplete, its reversal and addition checks are skipped for that family and listed under "Not checked". Never fill the gap from memory. The harness check (Step 3) and the Claude Code doc checks still run if their own sources arrived.

## Reading traps

Patterns of quotes that read as universal and are not. Never cite this list on a card: cite the fetched text, and if a pattern no longer appears in the docs, ignore it.

- **Single-model advice.** Advice to remove self-check instructions may name one model only, while another guide or the Claude Code best-practices page says a real check that exercises the change is still worth doing. None of it covers second-agent review or checks of external state.
- **A guide's own example sets a default.** A frontend example in a guide may itself ban a palette or style. A rule in the file fighting that same default can be useful again on that model, not stale.
- **"Never" is read as absolute.** A guide may say the model treats an instruction containing "never" as absolute and suggest rewriting absolute rules with scope and reason. That is conditional advice about accumulated cautions. A deliberate absolute, or a guardrail that already states its exception, is not a rewrite candidate.
- **The two Claude Code pages disagree.** One may list project layout among things to keep while the other says to stop describing architecture and file layout. Treat an in-repo layout description as a Needs-your-call card that quotes both, never as a Safe fix.
- **"Remind near the end of the prompt."** A tip to pair an instruction with a reminder near the end of a long system prompt assumes the prompt ends there. A CLAUDE.md is not the end of the prompt: in Claude Code the global file is followed by project files, memory and session context. Do not recommend an end-of-file restatement on the strength of that tip.
