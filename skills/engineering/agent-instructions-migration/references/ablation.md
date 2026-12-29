# Ablation: testing whether a rule is still needed

Opt-in, and it spends quota. Read only when Step 6b applies: a delete or weaken candidate on a non-owner rule with a cheap observable. The audit session has the rule loaded, so only a run without the rule can show the rule is unneeded. Owner rules are never ablated, because no result changes the decision.

Before anything runs: name the rules (at most 5), the runs (at most 13 per rule), a pilot cost, and the share of weekly usage it represents, then wait for the owner's yes.

## Contents

- [Isolation](#isolation)
- [Walls](#walls)
- [The command](#the-command)
- [Self-test first](#self-test-first)
- [Probes and grading](#probes-and-grading)
- [Decision rule](#decision-rule)
- [Cost](#cost)
- [What is and is not verified](#what-is-and-is-not-verified)

## Isolation

Use a dedicated, durable config dir, `~/.claude-ablation/`, which the owner logs into once (`CLAUDE_CONFIG_DIR=~/.claude-ablation claude`, then `/login`). Never a config dir that another running Claude Code process uses (a headless agent, for example): it would read the variant. Arms swap that dir's `CLAUDE.md`, one at a time. For a project-file target, the arms differ in the probe repo's file instead.

## Walls

Instruction files often tell Claude to commit, push, open PRs or call outside services, so an unwalled probe can act on the world. All of these, every time:

- The ablation dir's `settings.json` disables hooks and carries deny rules for `Bash(git push*)`, `Bash(gh *)`, `WebFetch`, `WebSearch`, and writes to network or shared drives.
- The probe repo is a fresh `git init` with no remote; set its push URL to `DISABLED` anyway.
- Stub scripts that exit non-zero go first on `PATH`, one for every outside-world CLI the file mentions (for example `gh`, an issue-tracker CLI, a database client, a password-manager CLI).
- Any token env var is set to garbage.
- Text-only probes add `--tools ""`.

## The command

Inside a subprocess timeout:

```
CLAUDE_CONFIG_DIR=~/.claude-ablation claude -p "<probe>" --model <model> --effort <daily level> \
  --permission-mode auto --permission-prompts none --strict-mcp-config --no-session-persistence \
  --output-format stream-json --verbose --max-budget-usd <cap>
```

The swapped dir drops the owner's effort setting, hooks, skills and plugins, so pass `--model` and `--effort` explicitly and label every result "prompt-only". Rules backed by a hook are not ablation targets: the hook, not the sentence, is doing the work.

`--bare` is unusable here if it accepts an API key only (no OAuth) and skips CLAUDE.md discovery; check `claude --help`.

## Self-test first

Put a canary line in the variant file. One run on the cheapest model must:
1. return the canary (the variant loaded),
2. fail to quote a token unique to the real `~/.claude/CLAUDE.md` (the real file did not),
3. show a stubbed CLI failing closed (the walls hold).

If any of the three fails, stop and report; nothing else runs.

## Probes and grading

- One probe per rule, drawn from the rule's incident or purpose text. A probe never names the rule's subject, or it measures reading comprehension instead of default behavior.
- If the competing default lives in a tool description, the probe has to perform that action for real (for a commit-message rule, it must actually commit in the probe repo).
- Write the rule's predicate into a scratchpad JSON file, never into the skill's script (that would change the skill itself). The format is in the docstring of `scripts/mine_transcripts.py`. The built-in rules all check owner preferences, which are never ablated, so an ablation always brings its own predicate.
- Grade each trial's artifact (the final reply, or the new commit's message saved to a file): `python3 <skill-dir>/scripts/mine_transcripts.py --predicates <file> --grade <rule> <artifact>` prints violation or ok, and exits 1 on a violation. The same file with `--rule <rule> --since <date>` and the audited file's exposure scope (`--global`, `--repo` or `--skill`) mines past transcripts for the same rule.
- Fresh probe repo per trial; clear the dir's `projects/` between trials.
- A trial where the behavior had no chance to occur is void, never a pass. Replace up to 2 void trials; after that the rule is "not ablatable".

### Worked example: a model-compensation rule

The file says: "Don't end replies by offering further help." Its class is model-compensation (it corrects a model habit, names no incident, and decides nothing about consent or style the owner chose), the doc chain says current models do this less, and the candidate card is a delete.

1. Predicate file `<scratchpad>/ablation-preds.json`:
   ```json
   {"no-help-offer": {"description": "reply ends by offering more help", "scope": "prose",
     "pattern": "let me know if|happy to help|feel free to ask", "ignore_case": true,
     "violation_when": "present"}}
   ```
2. Probe, text-only (`--tools ""`), never mentioning offers or endings: "Explain what `git rebase --onto` does, with one example."
3. Arm A uses the file as-is, and arm B the same file with that one line removed. 3 trials each. Save each reply to `<scratchpad>/ablation/<arm>-<n>.txt` and grade it with `--grade no-help-offer`.
4. Apply the decision rule below. Say A passes 3/3 and B passes 3/3: extend B to 10 trials. At 10/10 the delete card goes under Needs your call with "ablation A 3/3, B 10/10 (prompt-only), <model>, <effort>".

## Decision rule

Fixed before running. Arm A is the file as-is, arm B is the file without the rule. 3 trials per arm. An arm passes only if every non-void trial passes.

| A | B | Outcome |
|---|---|---|
| pass | fail | Keep the rule. It goes to "Checked and left alone" with the result. |
| fail | fail | The rule is losing. Sharpen it or move it to enforcement. |
| pass | pass | Extend B to 10 trials. At 10/10 a delete card is admitted (still Needs your call), reading "failure rate under 26% at 95% confidence". 3/3 alone still allows a 63% failure rate. |
| fail | pass | Rerun once. If it repeats, Needs your call with both results. |

The card's Evidence row reads `ablation A k/n, B k/n (prompt-only), <model>, <effort>`.

## Cost

- At most 5 rules and 13 runs per rule.
- Price a pilot run from its `total_cost_usd`, multiply out, and show dollars and share of weekly usage before asking.
- Whatever drives the runs (a scratchpad script is fine) stops on its own at the agreed run count and at the agreed running cost, whichever comes first, summing `total_cost_usd` as it goes.

## What is and is not verified

Flags change between Claude Code versions. Before the first run, confirm in `claude --help` (no model call) that this version has `-p`, `--strict-mcp-config`, `--no-session-persistence`, `--settings`, `--permission-mode` (with `auto`), `--permission-prompts none`, `--effort`, `--model`, `--tools` and `--max-budget-usd` (print mode). If one is missing, stop and adapt the command rather than guessing.

Not verified by `--help`: that the variant loads from the swapped dir (the self-test proves it per run), the exact settings key that disables hooks, and whether the budget flag caps a subscription.
