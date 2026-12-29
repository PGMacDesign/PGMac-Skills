# The conciseness rule: offering it, and checking it first

A field-tested addition, plus the conflict scan that has to run before it goes anywhere near a file. Model tags matter here. Guides have differed between models on how long default replies run, whether lowering effort shortens visible output, and how literally a model follows writing-style rules (on a model that follows style rules closely, a "fragments are fine" clause can make its prose choppy). Check the fetched chain for what it says about the models in use before assuming the rule transfers.

This exists because pasting the rule in blind is the failure mode. Most instruction files that need this rule already contain a clause that contradicts it, usually one written to fix the opposite problem on an earlier model. Two rules on the same axis do not average out: the model resolves them by picking whichever reads as more specific, which means the user gets an outcome nobody chose.

## Contents

- [When to offer it](#when-to-offer-it)
- [The rule](#the-rule)
- [Variations](#variations)
- [The conflict scan](#the-conflict-scan)
- [Where it goes](#where-it-goes)
- [If they already have a conciseness rule and it is not working](#if-they-already-have-a-conciseness-rule-and-it-is-not-working)

## When to offer it

Ask before proposing, in plain words: **"Is Claude Code too wordy in its responses?"**

Ask it rather than inferring it, because the answer is a preference and the docs cannot supply it. A guide may say a model's default responses run long, or that effort settings change thinking volume more than visible length, which makes prompting the lever. That establishes the lever exists. It does not establish that this user wants it pulled: some people want the detail, and a conciseness rule imposed on someone who reads every word is a downgrade.

Three branches follow:

- **No conciseness rule in the file, and they say yes.** Propose the rule. Run the conflict scan first, always.
- **No conciseness rule, and they say it is fine.** Drop it. Record in the report that the check ran and the user declined, so a later run does not re-litigate it.
- **A conciseness rule already exists and they still say yes.** Do not add a second one. Go to [the last section](#if-they-already-have-a-conciseness-rule-and-it-is-not-working): something is suppressing the rule they have, and adding another copy makes the file harder to reason about without fixing the cause.

## The rule

A field-tested version:

```text
**Lead with the outcome, then cut hard.** Your first sentence should answer what happened or what
you found: the thing the reader would ask for if they said "just give me the TLDR." Supporting
detail comes after, and only detail that changes what they do next. Concise is the default for
everything you produce, in conversation and in written deliverables alike (plans, tickets, PR
descriptions, PR comments, docs), and you expand only when more depth is explicitly requested: no
filler sections, no redundant summaries, no boilerplate. In direct conversation, grammar is not a
goal, so fragments, dropped articles, and clipped sentences are fine wherever they carry the same
information in fewer words. In anything durable or outward-facing, hold the same concision bar but
keep it readable, since it goes out under your author's name to people who were not present: short
complete sentences rather than telegraphese.
```

**The last two sentences are the load-bearing part, and they are the part people delete.** They draw a seam: concision applies everywhere, grammar is sacrificeable only where the author is the only reader. Strip that seam and you get telegraphese in PR descriptions and tickets, which teammates then have to decode, under the author's name. If a user wants it flat, that is their call, but say what it costs before they take it.

Adapt the wording to the file's voice rather than pasting it into a register it does not match. A file with a distinctive tone that suddenly contains someone else's paragraph reads as borrowed, and borrowed rules get deleted.

## Variations

**Short, for a file that is already lean:**

```text
**Lead with the outcome, then cut hard.** First sentence answers what happened or what you found.
Only detail that changes what I do next. Concise by default everywhere; expand when I ask. In chat,
grammar is not a goal. In anything durable, stay concise but readable.
```

**Chat only, for someone who does not want it touching written deliverables:**

```text
**Lead with the outcome, then cut hard.** First sentence answers what happened or what you found,
then only the detail that changes what I do next. In conversation, grammar is not a goal: fragments
and clipped sentences are fine when they carry the same information in fewer words. This applies to
how you talk to me, not to documents you write.
```

## The conflict scan

Run this over the whole file before proposing anything. Every item below is a kind of clause commonly found in a file whose owner was about to paste the rule in.

1. **Clarity-over-brevity clauses.** "If you have to choose between short and clear, choose clear." Direct reversal, and it usually sits in the same paragraph the new rule would replace.
2. **Anti-compression clauses.** "Not by compressing into fragments, arrow chains, or jargon." Often written from readability guidance, so it is not stale, it is a genuine tradeoff the user is choosing against.
3. **A tone restatement elsewhere in the file** (often a short block near the end, such as a `<tone_preference>` tag). If it says anything different from the new rule, the file now holds two positions and the model picks one. Update it in the same edit or do not edit at all. Do not assume it is read last: in Claude Code, project files, memory and session context load after the global file.
4. **Rules mandating explanation or detail.** "Always explain your reasoning", "include full context", "walk me through it". These are scoped to particular situations and can coexist, but only if the new rule's "expand only when asked" clause is understood to cover them. Name them explicitly so the user decides.
5. **Durable-writing rules the grammar clause would damage.** Any instruction governing PR descriptions, commit messages, tickets, docs, or review comments. These are where telegraphese does real harm, and they are the reason the rule carries its seam.
6. **What the harness already provides.** Check the running session's own system prompt before calling this a gap. A Claude Code harness may carry conciseness or scope guidance of its own, and a rule duplicating it earns nothing. Same filter as every other candidate addition.

Style rules are not conflicts. A punctuation ban, a required comment prefix, a formatting convention: all orthogonal, leave them alone.

## Where it goes

Every card here goes under Needs your call, because the rule relaxes grammar norms and Safe fixes hold only add cards that keep existing text verbatim and relax nothing. What the conflict scan found decides how many cards there are:

- **The scan found nothing to change.** The rule goes in as a pure insertion into the communication or working-style section: the card anchors on an existing line, and its Proposed text is that line verbatim followed by the rule (or the card has no anchor and appends). It still goes under Needs your call, not Safe fixes: the grammar clause grants a permission ("fragments ... are fine"), which relaxes how Claude writes, and Safe fixes hold only text that relaxes nothing (the checker's wording scan refuses it there). Fill in its "Now allows / now refuses" line.
- **The scan flagged a clause.** Replacing it is a rewrite of existing text, so every card that touches it goes under Needs your call, whatever its class, with the flagged clause quoted and the owner's answer to the "too wordy" question on the card. The flagged clause is usually an owner preference: its card is a sharpen (the owner asked for this change in the session), and it carries the "now allows / now refuses" line. Replacement, not a second rule beside it, is still the goal, since an addition next to a contrary clause leaves both positions in the file.

The places a full change touches, each its own card, named in each other's TLDR so the owner picks them together:

1. **The communication or working-style section**, as above.
2. **Any restatement of tone elsewhere in the file**, if one exists, rewritten to agree (Needs your call, since it rewrites). If none exists, do not add one: guide tips about a reminder near the end of a long prompt assume the prompt ends there, and a CLAUDE.md does not.
3. **The written-deliverables rule**, if one exists, extended to name the surfaces the user cares about (PR descriptions, PR comments, tickets, docs) and to carry the readability seam. A pure extension keeps the existing text verbatim, but this rule is usually the owner's, and owner rules never sit under Safe fixes: it is a sharpen under Needs your call.

Prefer folding into existing sections over adding a new one. The rule is about reducing output; a new section that duplicates an existing one is a poor advertisement for it.

## If they already have a conciseness rule and it is not working

Adding a second copy is the wrong move. Look for the cause, in this order:

1. **A contradicting clause elsewhere in the file.** Run the conflict scan. This is the usual answer, and it is usually item 1 or 2.
2. **A disagreeing restatement elsewhere in the file.** Easy to forget when the main rule was edited.
3. **The rule is buried mid-file among many others.** Offer to move it to the top of the communication section rather than to strengthen it or add a copy.
4. **The rule states a preference without stating the target.** "Be concise" gives nothing to aim at. "Lead with the outcome, then only detail that changes what I do next" is checkable. Rewrite for a target rather than adding emphasis.
5. **The user's own requests are pulling the other way.** If they routinely ask for explanations, comparisons, or plans, the model is reading the immediate request correctly and the file is not the problem. Say so instead of editing.

Reaching for emphasis (bold, caps, "ALWAYS") on a rule that is losing is the one move to avoid. If the rule is competing with something, emphasis does not settle it, and models tend to read inflated emphasis as a reason to over-apply the instruction elsewhere.
