# Invariant Catalog

The output template, the litmus question, and worked patterns for the bug classes that recur in async and stateful code. The patterns use client-app examples (uploads, polling, optimistic sends) because those make the shapes easy to see, but each one generalizes to servers, workers and pipelines.

## What qualifies as an invariant

An invariant is a property of a stateful or async system that must hold across its entire lifecycle: every bail path, every retry, every late callback, every reorder. It is a law, not an outcome.

- Acceptance criterion (not an invariant): "the user can attach an image to a message."
- Invariant: "an acquired attachment slot is released exactly once, on every exit path including cancellation."

Many of the most expensive bugs to find in review or production are invariant violations, not missing features. Writing the laws down before building turns a subtle bug found late into a test that fails on day one.

## The litmus question

For any operation that completes asynchronously or holds state, ask:

> **What happens if this operation completes *after* the user has already moved on?**

If the honest answer is "it would clobber fresh state", "it would double-release a resource", "it would resurrect a cancelled thing" or "I'm not sure", you have an invariant to write. Sibling questions that surface the same bug classes:

- What if this fires twice? (idempotency, exactly-once)
- What if two of these run at once? (single writer, ordering)
- What if a stale response lands after a fresh one? (epoch, staleness)
- What if the operation is cancelled mid-flight? (clean teardown)
- What if the background loop fires while the user is mid-interaction? (writer isolation)
- Can this value ever legally go backwards? (monotonicity)
- What if the thing it waits for never arrives? (bounded waits)

## The template

```markdown
## Invariants

### <Component / state machine>
1. **<name>**: <the one-sentence property that must always hold>.
   - Guarded by: <the mechanism: epoch check, idempotent set, single owner, deadline, etc.>
   - Test: <the test that proves it on the violating path>
2. ...
```

Aim for 3 to 6 invariants per state machine. Fewer than 3 usually means the bail paths have not been examined. More than 6 usually means the component boundary is wrong or the work spans several state machines (and could ship as several changes).

## Worked patterns

The shape of each pattern carries over even when the domain differs.

1. **Exactly-once slot release**: an acquired upload or processing slot is released exactly once, whether the operation succeeds, fails or is cancelled.
   - Guarded by: a single release point reached on every exit, or an idempotent slot-holder set (releasing an already-released slot is a no-op).
   - Test: cancel mid-upload, assert the slot count returns to baseline and that a second release is a no-op. Audit every bail path: a missing release on one error branch is the classic sibling bug.

2. **Epoch-checked async completions**: an async completion (network response, upload finish, job result) only applies if it belongs to the current epoch or generation. Stale completions from an earlier context are dropped, never applied.
   - Guarded by: stamp each request with an epoch or generation counter, compare on completion, drop if stale.
   - Test: start request A, advance the epoch (the user navigates away or resets), let A complete late, assert A's result is dropped and current state is untouched.

3. **Single-writer state**: exactly one code path owns writes to a given mutable field. Every other path reads it or asks the owner to change it.
   - Guarded by: make the field private to its owner and expose a request API, not a setter.
   - Test: drive two would-be writers concurrently, assert no lost update and no torn state.

4. **Drop-before-stage ordering**: when a resource is removed and replaced (a media attachment swapped, say), the removal fully commits before the replacement is staged, so the new item can never be reconciled against the old item's identity or consume a slot the old one still holds.
   - Guarded by: an ordering guarantee (removal commits, then staging begins, never interleaved).
   - Test: remove then add in rapid succession, assert the final state reflects the new item and no ghost of the old one remains.

5. **Background refresh never touches paging**: a background poll or refresh updates content but never changes the user's pagination cursor, paging flags or scroll position. The two are independent writers and must not race.
   - Guarded by: the poll writes only the content store; paging owns the cursor and flags exclusively.
   - Test: page to cursor N, fire a poll, assert the cursor and paging flags are unchanged and no page was skipped or duplicated.

6. **Monotonic markers**: a progress or read marker (such as a `lastReadAt` timestamp or a sequence number) only ever advances. No code path, including late or out-of-order completions, can move it backwards.
   - Guarded by: write through a single `max(current, incoming)` setter, never a raw assignment.
   - Test: apply updates out of order (newer, then older), assert the marker holds the newest value.

7. **Id-only reconciliation**: an optimistic local insert is reconciled against the server response by stable id only, never by array position, content equality or timestamp heuristics, so a second concurrent insert cannot be reconciled into the wrong slot and a server echo cannot duplicate a local item.
   - Guarded by: a client-generated stable id carried through the round trip, and dedupe by membership on that id.
   - Test: fire two optimistic inserts before either response lands, assert each reconciles to its own id; replay the server echo, assert no duplicate appears.

8. **Idempotent holder set**: adding a holder that is already present, or removing one that is already absent, is a safe no-op, never a double count or an underflow.
   - Guarded by: set semantics rather than a counter (membership, not arithmetic).
   - Test: add the same holder twice then remove it once, assert it is absent (not "present with count 1").

9. **Deadline-bounded waits**: every async wait (a gate, a continuation, "wait until X") has an explicit timeout, so no wait can block forever.
   - Guarded by: a deadline on every await; on expiry, fail and clean up rather than hang.
   - Test: induce a condition that never resolves, assert the wait times out and cleans up instead of hanging. This is also what keeps a serial test suite from stalling.

Several of these carry both a safety half and a liveness half. Exactly-once release (1) is a single law with both: "never released twice" is the safety half, "always released once" is the liveness half, and a test should exercise each. Deadline-bounded waits (9) is the liveness partner for most gating logic, which otherwise only states what must never happen.

## Why confirm ambiguous invariants with the user

A wrong invariant is worse than a missing one: it builds a guard around the wrong property and gives false confidence. When the spec and code support two defensible laws, ask (with a recommendation) rather than pick silently. That is the whole purpose of the bounded interview.
