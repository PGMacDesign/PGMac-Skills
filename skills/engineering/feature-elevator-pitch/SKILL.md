---
name: feature-elevator-pitch
description: "Turns a code change into a one-to-three sentence elevator pitch that says who benefits and how, in plain words instead of implementation details."
when_to_use: "Use when the user says \"elevator pitch this\", \"give me the elevator pitch\", \"pitch this PR\", \"who is this for and why do they care\", \"explain the benefit, not the feature\", \"sell this change in a sentence\", or wants a plain-language \"why it matters\" line for a pull request, issue, release note or team update. Also use it when writing a pull request body whose template has an Elevator pitch line, even if the user never asks for a pitch. Not for long product proposals or pitch documents, and not for summarizing what the code does (that is a TLDR or a list of changes)."
license: MIT
argument-hint: "[PR number or URL, branch, issue, or a description of the change]"
metadata:
  version: "0.1.0"
  status: "beta"
  claude-app: "yes"
---

# Feature elevator pitch

A summary says what changed. An elevator pitch says who should care and what they get. People skim a pull request, issue or release note to decide whether it matters to them, and the pitch answers that in their terms. So it talks about outcomes (time saved, risk avoided, something now possible), not mechanisms (a new endpoint, a new flag, a refactored class).

## 1. Find the change

Use the first source that applies:

1. **A description in the request** ("pitch the new rate limiter"): use it, and read the code it points at if the description is thin.
2. **A pull request number or URL**: read its title, description and diff (with GitHub's `gh` CLI: `gh pr view <pr> --json title,body` and `gh pr diff <pr>`). Pass a URL whole, not just its number, so `gh` reads the right repository.
3. **An issue or ticket**: read its problem statement with whatever tracker access is available.
4. **A branch name**: diff that branch against its base without checking it out (`git diff origin/<default branch>...<branch>`).
5. **Nothing given**: the current branch, diffed against its base (`git diff $(git merge-base HEAD origin/<default branch>)`), plus any uncommitted changes. If the branch is stacked on another feature branch, diff against that parent instead, or the pitch picks up the parent's changes too.

If you can't run commands or reach the source (in the Claude app, for example), ask the user to paste the diff, the pull request description or a few sentences about the change. Don't pitch from a title alone.

An issue's problem statement is often the best evidence of who hurts today, and the diff says what actually shipped. When they disagree, the diff wins: pitch what the code does, not what the issue hoped for.

## 2. Pick the audience

Ask "whose day gets better, or whose risk goes down, once this is live?" This tells you whose problem to describe. It doesn't mean the pitch has to name them. Be concrete:

- **User-facing features**: the person who chooses to use the feature, or the customers they serve.
- **Security, reliability, performance**: the people who feel the failure, such as users who'd hit the outage, or the team on call for it.
- **Developer-facing changes** (flags, tooling, CI, refactors, test infrastructure): the engineers who build on it next.
- **Cleanup with no visible effect**: the next person to touch the code, or whoever pays for what was removed (build time, bundle size, cloud cost).

If two audiences benefit, lead with the main one and give the other one clause at most. Don't list everyone.

## 3. Write it

Shape: **the problem as it stands today, then what this change does about it.** One to three sentences, in the voice you'd use explaining it to a teammate at their desk.

- Open with the pain or risk, concretely: what goes wrong, for whom, and why it matters. A reader who recognizes the problem cares about the fix. A reader handed a list of benefits has to work out why they should.
- Then turn to the change, and make the next sentence follow from the first ("Now...", "This brings in..."). Problem then answer reads as one thought. Two facts side by side read as disjointed.
- Let the audience show up inside the problem ("When an upload fails halfway...") or as a casual "you". Don't open by addressing a role ("You on the support team..."): it reads like a form letter.
- Turn every mechanism into its consequence. "Adds a retry queue for webhooks" becomes "deliveries that hit a brief outage now go through on their own".
- Plain words. No class names, endpoints, ticket numbers or file paths. If you need a technical noun, it probably belongs in the summary instead.
- Be honest about size. Use "should", "helps" or "reduces" for outcomes the change makes possible but doesn't guarantee. Never invent numbers. Quote a limit or time window only when the code sets it.
- Small changes still get a real pitch. Even a one-line change solves some problem, so find it rather than writing "no user impact".
- Groundwork with no visible effect yet (a dependency, a flag, a schema change ahead of a feature): the problem is the hard part the follow-up would otherwise carry. If the diff confirms nothing running changes, end with "without changing anything that runs today" as a closing clause, not a sentence of its own. A migration or a new flag check can still change running behavior, so say less when it's not clear.
- No em-dashes. Use commas, colons or separate sentences.

### Examples

A new feature:
> **Elevator pitch** Opening a note with no signal used to leave you staring at a spinner, locked out of your own writing. Notes you've opened recently now stay readable offline, so a bad connection no longer gets in the way.

A security fix:
> **Elevator pitch** Password reset links never expired, so one forgotten in an old inbox could still take over an account months later. Links now stop working after an hour, which closes that gap without changing how a normal reset feels.

A bug fix:
> **Elevator pitch** Going back a step in checkout wiped the address you'd just typed, so people had to start over or gave up. The form now keeps what you entered as you move between steps.

Groundwork for a later feature:
> **Elevator pitch** Importing spreadsheets means parsing a messy file format, which is exactly the kind of code nobody should write by hand. This brings in a well-tested parser ahead of the import feature, without changing anything that runs today.

An internal refactor:
> **Elevator pitch** Every new chart type meant copying the same axis and legend code into another file, and a fix had to be made in every copy. Now they share one implementation, so new charts are quicker to add and a fix lands everywhere at once.

Weak versions, and why:
- "Adds `OfflineNoteCache` and wires it into the note loader." Mechanism only: no problem, no audience. That's a summary.
- "This improves the user experience." No problem named, nothing specific.
- "Cuts abandoned checkouts by 40%." An invented number.
- "You on the mobile team get a cache layer for note bodies instead of refetching." Opens by addressing a role, and it's still about the mechanism.

## 4. Deliver

- **On its own**: give the pitch as a `> **Elevator pitch** ...` line, ready to paste anywhere. If the audience is a judgment call, pitch for your best guess and offer one alternative audience in a single line.
- **In a pull request body**: if the repo's pull request template has an Elevator pitch line, fill that in. Otherwise put the line near the top, directly below any summary or TLDR line, as its own blockquote paragraph with a blank line between them so they render separately.
- **Adding it to an existing pull request**: fetch the live description right before editing (`gh pr view <pr> --json body -q .body`), insert only the pitch line, and write the whole description back. Never rebuild a description from memory or an earlier copy: that overwrites whatever others added since.
