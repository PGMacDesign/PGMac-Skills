# Why derive invariants up front

The reasoning behind the skill's rules. Read this when the user asks why the step exists, or when you are tempted to skip reading the code or to stretch the interview.

## The failure it prevents

Picture a feature with a polling loop, optimistic sends and media uploads that is built with no invariants written down. Every lifecycle law it needs (exactly-once slot release, epoch-checked completions, a poll that never touches paging, a read marker that never goes backwards, id-only reconciliation) still exists. It just gets invented late, under review pressure, one finding at a time.

Late derivation is expensive in a predictable way:

- **Each law discovered in review costs a full round.** A reviewer, human or automated, flags one instance. The author fixes that instance. The next round samples a sibling path that breaks the same law, and the cycle repeats. Review loops stretch to many rounds this way.
- **Fixes made under pressure are instance-shaped, not law-shaped.** Without the written law, the fix patches the flagged branch and misses the other bail paths that violate the same property.
- **A clean review round proves little.** Reviewers, and automated ones especially, sample paths unevenly, so a quiet round does not show that the law holds. Only a test written against an explicit invariant does that.

Derived up front, each law is a named test target from the first commit. The whole bet is to move invariant discovery from review time (expensive, instance-shaped, adversarial) to plan time (cheap, law-shaped, collaborative).

## Why read the code, not just the spec

Specs describe intent; code defines the state machine that will actually run. Deriving from prose alone produces plausible invariants that miss the real exit paths, or that duplicate guards the codebase already has under a different convention (a new staleness flag invented next to an existing generation counter, for example). A short read of the touched files anchors the laws to the lifecycle that will execute. When the code is not available, the skill still works from the spec, but it labels the result so nobody mistakes it for a code-checked list.

## Why the interview is bounded

The skill usually runs after the design has been discussed or reviewed. An open-ended interrogation here reopens the plan and spends the user's patience on questions the spec or code already answers. The only questions worth asking are ones where two defensible laws exist and choosing wrong builds the wrong guard. Hence: at most six, batched, each with a recommended answer, and skipped entirely when nothing is ambiguous.

## Why "no invariants" is a valid answer

Stateless work (CRUD endpoints, copy, styling) has no lifecycle to legislate. Padding an Invariants section with restated acceptance criteria dilutes the signal. Each invariant is meant to become a test and a review checkpoint, so every non-law in the list is wasted rigor, and it trains readers to skim the section when it matters.
