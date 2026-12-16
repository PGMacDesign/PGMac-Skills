---
name: derive-invariants
description: "Writes down the always-true rules (invariants) that a feature's async and stateful parts must obey, before anyone builds it."
when_to_use: "Use when the user asks to derive invariants, add an Invariants section to a ticket, plan or spec, list the lifecycle laws or state machine rules before implementation, or asks 'what are the invariants for this?' about a spec pasted inline or a ticket in any tracker. Also use when a plan with queues, retries, slots or other counted resources, polling or websocket loops, optimistic UI, caches, cancellation or multi-writer state is about to be built and has no Invariants section, even if the user never says 'invariant'. Not for reviewing code or a pull request, fixing a race condition already in the code, writing the tests themselves, building the feature, or open-ended stress-testing of a whole design."
license: MIT
argument-hint: "[ticket id, plan path, or paste a spec]"
metadata:
  version: "0.1.0"
  status: "beta"
  claude-app: "yes"
---

# Derive Invariants

Turn a plan into the laws of its state machines before anyone writes code. Given a ticket, plan doc or pasted spec, find the stateful and async components, derive the lifecycle invariants that must hold no matter how events interleave, settle the few genuine ambiguities with a short interview, and record the result as a fixed-format **Invariants** section on the source.

Why it matters: invariants that nobody wrote down still exist. They just get discovered late, one review finding or production bug at a time, and each late discovery gets patched for the one path someone noticed instead of every path that breaks the same law. Written up front, each law is a test target on day one. `references/rationale.md` has the longer argument; read it if the user asks why, or if you are tempted to skip reading the code or to pad the interview.

This skill derives and records. It does not build the feature, review code, or write the tests.

## What an invariant is (and is not)

An invariant is an always-true law of a state machine, regardless of async event ordering. It is not an acceptance criterion. Acceptance criteria describe happy-path outcomes ("the user can attach an image"). Invariants describe what must never break while the system does anything ("an acquired upload slot is released exactly once on every exit path, including cancellation").

The litmus question:

> **What happens if this operation completes *after* the user has already moved on?**

If the answer is "clobbers fresh state", "double-releases", "resurrects a cancelled thing" or "not sure", that is an invariant to write. Each one is a single sentence and falsifiable: a concrete test could violate it. Read `references/invariant-catalog.md` before deriving. It holds the output template, sibling litmus questions, and nine worked patterns.

## The procedure

### 1. Read the source

The spec can arrive in several shapes:

- **A ticket in a tracker** (Linear, Jira, GitHub Issues, Asana or anything else). Read it with whatever tracker tool is connected. Read the comments as well as the body, because comments are where scope gets corrected, and when they conflict with the body the later comment usually wins. Follow links to plan docs. If no tool can reach the tracker, ask the user to paste the ticket text.
- **A plan or design doc** on disk or uploaded. Read the file.
- **Pasted text**, including the output of an earlier planning or design-review session. Use the conversation content.

Note where the section will be written back in step 6. If the source already has an Invariants section, you are updating it: check each existing law against the plan, keep what still holds, and add what is missing.

### 2. Read the code the plan touches

Invariants derived from prose alone miss the real lifecycle. Find the component that owns the state (the manager, store, service, reducer or view model), its exit paths, and any guards it already has. Existing conventions matter: if the codebase already stamps fetches with a generation counter, the new invariants should reuse that mechanism rather than invent a parallel one.

When there is no repository to read (for example in a chat app), ask once for the code that owns the state to be pasted or uploaded, naming the specific pieces you need: "the class that manages the upload queue and whatever calls its cancel path". If the user cannot provide it, derive from the spec alone and say so at the top of the section: "Derived from the spec only. Check each law against the code before building." The output is still useful, just less anchored.

### 3. Detect stateful and async components

Scan the plan for anything with a lifecycle: concurrency, retries or backoff, async completions (network, upload, animation, background job), queues, slots or other counted resources, polling or websocket loops, optimistic UI with reconciliation, caches and invalidation, multi-writer state, pagination cursors, cancellation paths.

Name each one as a component or state machine ("Upload slot manager", "Message polling loop", "Optimistic send pipeline"). This grouping structures everything after it.

If nothing qualifies (stateless CRUD, copy changes, pure styling), say so plainly and stop. A section padded with restated acceptance criteria teaches readers to skim past the real laws next time.

### 4. Derive candidate invariants per component

For each component, apply the litmus question and the catalog patterns to the spec and the code. Aim for 3 to 6 invariants per state machine. Fewer than 3 usually means the bail paths have not been examined. More than 6 usually means the plan spans more than one state machine, so split the group (which also hints that the work should ship as separate changes, one state machine each).

Each candidate gets a name, the one-sentence law, the mechanism you would propose to guard it, and the test that would prove it on the violating path.

Pair every safety law ("X never happens") with its liveness partner ("Y always eventually happens"), either as its own invariant or named inside the same one. Code that does nothing satisfies every safety law, so a list of only safety laws can be passed by a feature that is broken.

Mark any candidate where the intended behavior is genuinely unclear. Those feed step 5.

### 5. Ask a short, bounded set of questions

Ask only about real ambiguities in intended behavior: places where the spec and code support two defensible laws and picking the wrong one builds the wrong guard. Example: "When a poll lands while the user is paging back through history, should it merge into the loaded pages or only refresh the newest page?"

- At most 6 questions. If you have more, keep the 6 whose answers change an invariant the most.
- Never ask what the spec, its comments or the code already answers. Finding that is your job.
- Ask them in one batch, each with your recommended answer, so the user can confirm with one word.
- Zero questions is a fine outcome. Skip the interview when nothing is ambiguous.

This is not a design review. The design has presumably been discussed already, and reopening it here wastes the user's patience. The questions exist only to pick between candidate laws.

### 6. Write the Invariants section back

Use this exact structure (also in `references/invariant-catalog.md`):

```markdown
## Invariants

### <Component / state machine>
1. **<name>**: <one-sentence always-true law>.
   - Guarded by: <proposed mechanism: epoch check, idempotent set, single owner, deadline, ...>
   - Test: <the test that proves it on the violating path>
```

Numbered, one sentence per law, falsifiable, grouped by component. Then persist it:

- **Ticket in a tracker, with a write tool connected**: show the user the section first and ask before editing the ticket, since it is often shared with a team. Once they agree, add the section to the ticket description. Most trackers replace the whole description on edit, so re-fetch it immediately before writing (the interview took time and someone may have edited it) and write back that fresh body with only the Invariants section added or replaced. Use the tool's append or patch operation instead if it has one. Change nothing else: not status, priority, assignee, labels or estimate.
- **Plan file**: edit the file, placing the section after the design or approach content.
- **Pasted spec, or no way to write to the source**: output the section in the conversation as a block the user can paste, and say where it belongs.

### 7. Hand off

Report in a few lines: the components found, the invariant count per component, any interview answers that decided a law, and where the section now lives. Point out that whoever builds the feature should turn each invariant into a test that exercises its violating path, and that reviewers can check the change against the list.

## Gotchas

- **Instance-shaped laws.** "The upload error handler releases the slot" is a fix for one branch. "A slot is released exactly once on every exit path" is the law. Write the law, and list the paths in the Test line.
- **Acceptance criteria in disguise.** If a line describes what the user sees on success, it is not an invariant. Drop it or rewrite it as something that must hold during failure, retry, cancellation or reordering.
- **Inventing a mechanism the code already has.** Check step 2 findings before proposing a guard.
- **Silent picks.** A wrong invariant is worse than a missing one, because it builds a guard around the wrong property and gives false confidence. When two laws are defensible, ask.

## Bundled references

- `references/invariant-catalog.md`: the output template, the litmus question and its siblings, and nine worked patterns (exactly-once release, epoch-checked completions, single writer, monotonic markers, id-only reconciliation, deadline-bounded waits and more). Read before step 4.
- `references/rationale.md`: why deriving invariants late is expensive, and why the code-reading step and the interview cap exist.
