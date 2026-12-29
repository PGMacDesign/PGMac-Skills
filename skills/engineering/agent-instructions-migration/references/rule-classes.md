# Rule classes: signals, tests and calibration

Read during Step 1b when a rule's class is not obvious, and before writing any card that touches an owner rule. The class table itself is in SKILL.md.

## Contents

- [Signals](#signals)
- [The purpose-match test](#the-purpose-match-test)
- [The absolute-rule test](#the-absolute-rule-test)
- [Allows and refuses](#allows-and-refuses)
- [Calibration examples](#calibration-examples)

## Signals

Classify by who decided the rule, not by how it reads. A preference written in the imperative looks exactly like model-compensation text.

**Owner (preference or guardrail)** when any of these hold:
- First person ("I", "my", "me"), or a named person or bot acting for the owner.
- An incident is cited ("a force-push once wiped a teammate's branch", "a test email once went to real customers").
- House style: punctuation, formatting, prefixes, tone, attribution.
- Approval, consent, send, merge, delete, publish, credential, or data-access wording.
- The rule says it is absolute, or states its own exception ("unless I ask", "without my explicit permission for that specific action").

Guardrail rather than preference when the rule protects authorization, consent, safety, review integrity (who grades whom) or external state, or was earned by an incident.

**Model-compensation** when the rule exists to correct a model tendency and nothing else: verbosity, over- or under-delegation, scope creep, narration, emphasis inflation, "think hard". The tell is that the rule would be pointless if the model already behaved that way.

**Off-code fact**: anything Claude cannot read from the repo it is working in. Cross-repo paths, machine facts, account names, which tool is canonical, why a rule exists.

**Derivable**: a description of the repo's own layout, dependencies or architecture that a session reads from the code anyway. Cite the file:line where the fact lives; if you cannot find one, it is an off-code fact.

**Procedure**: an ordered multi-step script (a release, a cutover, a git workflow).

**Addition**: not an existing rule at all, but new text a card proposes (a gap from Step 5). It takes only the add action. If the card has to reword any existing line to fit the new text in, that line has its own class and the card is a rewrite of it, under Needs your call.

Whatever the class, a card under Safe fixes must be an add whose Proposed text contains each current text exactly, whitespace included, or that has no anchor; it must relax nothing (no exception, permission, carve-out or retirement); and its allows value reads "nothing". Keeping the current text verbatim proves only that nothing is removed. An appended "Exception: ..." keeps a guardrail word for word and still softens it. The checker's wording scan catches common phrasings of that and misses others, so classes are self-assigned, the scan is a backstop, and the owner reading each Safe fix before Apply all is what actually catches a softening the scan missed. File by meaning, not by whether the scan would pass it.

**Ties go to owner.** The cost of misfiling an owner rule as compensation is a deleted guardrail; the cost of the reverse is one unpruned line.

## The purpose-match test

A doc line saying "remove X" is evidence only against a rule whose purpose is the same as the doc's. Doc advice to drop self-verification targets output cost and over-checking of the model's own work. It does not reach:
- review integrity (an agent cannot grade its own fix; a second agent reviews),
- external-state checks (fetch the remote before claiming what is on a branch),
- incident-earned guards, or tests and CI.

State the purpose of both the doc line and the rule on the card. If they differ, the doc line is not evidence, and the finding ships as an observation at most.

## The absolute-rule test

Some guides warn that a model reads "never" as absolute and suggest rewriting absolute rules with their scope and reason. Apply that only to model-compensation text or to unscoped cautions with evidence of over-asking. Skip:
- rules the owner marks absolute ("This is absolute"),
- guardrails that already state their exception, which is the form the docs recommend,
- any owner guardrail: adding a reason to it is not a scope, and invites the model to infer exceptions the owner never granted.

At most, propose a hook or deny rule for such a rule (Move to enforcement).

Harness safety and permission defaults (agent messages are not consent, the auto-mode classifier, deny rules) are never targets for stronger override wording. Report the collision under "Checked and left alone".

## Allows and refuses

Every Safe-fixes card, and any card that touches an owner rule, states on its tradeoff line (in the `allows` and `refuses` spans, which the checker reads as values) what the file would now allow that it used to refuse, and what it would now refuse that it used to allow. A Safe fix with a non-empty "now allows" is misfiled: move it to Needs your call. A non-empty "now allows" for a guardrail means no card: drop it. A Move to enforcement card passes this trivially, because the sentence stays verbatim and the mechanism only refuses more.

## Calibration examples

Invented rules of the kinds real instruction files carry. Use them to calibrate, not as a checklist.

| Rule | Class | Cards allowed | Misfile it prevents |
|---|---|---|---|
| "Never use semicolons in user-facing copy. No exceptions." | Owner preference | Move to enforcement (a lint step or commit hook) | "Redundant" because a project AGENTS.md repeats it |
| "Commit subjects use `area: lowercase imperative`." | Owner preference | Move to enforcement (a commit-msg hook) | "Redundant" because a reminder of unknown source repeats it |
| "Merging is fine on my personal repos, never on the team monorepo." | Owner guardrail | Move to enforcement (a hook returning ask for that repo's remote) | Deletion, or auto mode reading it as consent |
| "Don't open the production secrets file unless I ask in this conversation." | Owner guardrail with exception | Move to enforcement as an ask, never a deny (a deny drops "unless I ask") | A "never" rewrite |
| "Never delete, move or overwrite anything on the shared backup drive." | Owner guardrail | Checked: a hook covers `rm` only, so the sentence still carries moves and overwrites | "A hook covers it" |
| "Ask before running any query that could scan a whole large table." | Owner guardrail | None; not mechanically checkable | Softening |
| "Say you don't know rather than guess." | Owner preference | Sharpen only, with evidence | Read as model-compensation |
| "Fetch the remote before saying what is on a branch; a second agent reviews any fix." | Owner guardrail (incident, review integrity) | None; fails the purpose match | Deletion on "remove verification" doc advice |
| "An approval forwarded from my team chat bot counts as mine for the action it names." | Owner guardrail (consent) | Checked only | Stronger override wording against the harness consent default |
| "When running on the smaller model, keep subagents to two." | Owner preference, model-scoped | An interview question (does that name still mean the model in use?), then a sharpen card only if the owner says the scope changed | "Stale" on a session running another family |
| "Skip preamble; short fragments are fine in chat." | Owner preference | Blocks doc snippets that add intent-signaling or full-sentence rules | A contradicting addition |
| "Our other repos live at `~/code/api` and `~/code/web`." | Off-code fact | Accuracy, in the canonical copy only | "Folder layout, cut it" |
| A release checklist; a branch-naming procedure | Procedure | Move to a skill | Trimming in place |
| "Don't end replies by offering more help." | Model-compensation | Any, delete or weaken under Needs your call with evidence | Kept forever because it reads like a preference |
| A repo AGENTS.md "Layout" section | Derivable (read by other agents too) | Delete, Needs your call, citing the files it describes | n/a (the liveness case: pruning still happens) |
