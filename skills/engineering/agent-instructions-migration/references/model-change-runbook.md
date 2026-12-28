# Model-change runbook

The order of work when a new Claude model ships. This skill audits one file per run; a model change touches the global CLAUDE.md, several project files and many skills, so the order is by blast radius.

## 1. Before switching

On day one there are no transcripts from the new model to compare against. While still on the old model, save a dated baseline:

```bash
mkdir -p ~/.claude/migration-baselines
python3 <skill-dir>/scripts/mine_transcripts.py --global --days 30 \
  > ~/.claude/migration-baselines/<YYYY-MM-DD>-<old model>.txt
```

The baseline stays on this machine. Hand-label hits before trusting any line of it (the script says GATED until you do).

## 2. Global CLAUDE.md first

Find its source of truth before editing. If a sync job copies `~/.claude/CLAUDE.md` from another machine, the copy here is rebuilt on the next sync:
- run the audit wherever is convenient, but apply edits on the canonical machine (or write them as a patch for it);
- any section the sync leaves alone on this machine can be edited here.

Order inside the step: `/doctor prompt-audit ~/.claude/CLAUDE.md` if your Claude Code has it (approve nothing), then this skill, then ablation on at most 5 delete candidates if the owner opts in.

## 3. Project CLAUDE.md and AGENTS.md files

Highest blast radius first. Files read by unattended agents lead: a headless agent running under its own config dir, or another coding agent that reads AGENTS.md, will act on an edit without anyone watching, and a Claude-specific edit to a shared AGENTS.md changes another model's behavior too. One file per run.

## 4. Skills

Rank by how often each skill actually runs: count skill invocations in recent transcripts under `~/.claude/projects`. Edits go through the skill-creator skill if it is available, with its eval runner before and after where the skill has evals.

## 5. Prompts in code are not this skill's job

Prompts that live in a repo (an agent's system prompt, a reviewer template, an LLM feature) are measured by that repo's own eval or bench, run once on the old model and once on the new. Model IDs and API parameters in code go to `/claude-api migrate` if it is installed. Prompts sent to non-Claude models are outside the Anthropic guides entirely.

## 6. After one to two weeks

Rerun the miner with `--since` set to the switch date and each file's exposure scope (`--global`, `--repo <root>`, `--skill <name>`). Rules whose violations rose on the new model become sharpen or move-to-enforcement cards in the next audit run.
