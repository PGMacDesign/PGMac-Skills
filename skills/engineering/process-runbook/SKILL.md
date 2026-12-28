---
name: process-runbook
description: "Writes a one-off runbook for a procedure someone will run by hand: a copy-button HTML page plus matching markdown, with verified expected outputs, stop gates and a real rollback."
when_to_use: "Use when the user is about to do something by hand against a live system and wants the exact steps: a data restore or backfill, a console fix for one account, a migration cutover, an incident remediation, a manual cleanup. Phrasings like 'write me a runbook', 'how do I do this on Monday', 'give me the console commands', 'walk me through doing this in prod', 'what are the exact steps', 'I need to run this against prod tomorrow', or asking how to carry out a fix that was just investigated. Also use for other one-off procedures a person follows by hand, outside code too: a test plan or staged rollout run step by step, a process handoff doc someone else will execute, or an HTML instruction page for either, even without the word 'runbook'. Not for automating the procedure as a script or pipeline, general how-to guides or tutorials, standing team documentation, incident postmortems, or planning a feature."
license: MIT
metadata:
  version: "0.1.0"
  status: "beta"
  claude-app: "yes"
---

# Process Runbook

## Why this exists

An operator running a production procedure by hand is in the worst possible position to think: it is
usually Monday morning, the data is real, the customer is waiting, and a mistake is expensive or
irreversible. Prose instructions fail there. What works is a page they can read top to bottom while
copying commands, where every step tells them what the correct output looks like so they can tell
immediately whether reality matched the plan.

The core move is that a runbook is not a script. A script executes; a runbook lets a human
*verify as they go*. That is what the `Expect:` values are for, and it is why they have to be real.

## Default assumptions

**One-off and specific.** Bake in the real IDs, real counts, real expected outputs. Do not
parameterize, do not write `<GROUP_ID>`, do not hedge with "roughly N". A specific runbook is
checkable; a generic one pushes the thinking back onto the operator at the exact moment they have
least capacity for it. Only generalize if the user says the runbook needs to be reusable.

**Two files, both times.** HTML for execution, markdown for the ticket. The HTML cannot be pasted
into a tracker or wiki and the markdown has no copy buttons, so neither alone is enough.

## Verify before you write

This is the rule that makes the rest work, and the one worth spending real time on.

Every value in an `Expect:` block has to come from actually running the read-only form of that step
against the live system before it goes in the page. Never write a plausible-looking count. The
failure mode is specific and nasty: a competent operator who trusts the runbook, hits a number that
disagrees with it, and quietly edits the query until it matches. A guessed expectation actively
causes that. If a value genuinely cannot be verified ahead of time, say so at the step
("no expected count, record what you get") rather than inventing one.

You often can't drive the operator's console or tool yourself, so verify each step through whatever
read-only access you do have against the environment the runbook targets: a read-only database
query, an API `GET`, a command's dry-run flag. When you check an ORM step through raw SQL, write out
whatever the ORM would add on its own (default scopes such as soft delete, tenant filters), or the
count you verify won't be the count the operator sees.

If you have no access at all (in the Claude app, or a system you can't reach from here), hand the
user the read-only commands first, ask them to paste the output back, and fill the `Expect:` values
from that. Whatever is still unchecked when you write the page gets marked as unverified at its step.

Same principle for the commands themselves. Do not include a step you have not confirmed runs. If
part of the procedure is unverifiable from where you sit, mark it explicitly as unverified rather
than letting it sit in the page looking like everything else.

## The recipe

Start from `assets/template.html` and `assets/template.md`. Both have marked blocks to replace; the
theme handling, copy buttons, and callout styles are reusable as-is.

1. **Facts table at the top.** Before any step: the IDs the operator will need, what is being changed
   and how many, what changes as a side effect for free, what is deliberately excluded and why, and
   an estimated time. The "for free" and "excluded" rows earn their place by preempting the two
   questions the operator would otherwise stop and re-derive mid-procedure.

2. **Read-only first, then freeze, then mutate.** Order the steps so nothing destructive happens
   until the selection has been counted, broken down, and captured. The natural shape is: open access,
   build the selection, count it, sanity-check its distribution, snapshot it, mutate, verify, eyeball.

3. **An `Expect:` block on every command that returns something.** State the exact output, formatted
   the way the tool will actually print it. This is the operator's control loop; a step without one
   is a step they cannot check.

4. **Stop gates that name the tempting wrong move.** Not "verify the count" but "if it isn't 184,
   stop, don't adjust the query to make the number fit, ping me instead." You are guarding against
   rationalization by a smart person under time pressure, so say out loud what the rationalization
   would look like.

5. **Gotchas inline at the step where they bite, each with its why.** A preamble of collected
   warnings gets skimmed and then re-encountered as a surprise. Put the trap next to the command that
   springs it and explain the mechanism, because an operator who understands the mechanism will spot
   the variant you did not anticipate. Two as calibration: a filter that separates genuine deletions
   from scheduled items, where omitting it publishes seven articles early; and looping over a frozen
   id list rather than the lazy query object, because the query re-evaluates and silently skips the
   rows already changed.

6. **A snapshot step before anything destructive, and say why it cannot be skipped.** Capture enough
   state to fully revert. Then give the actual reason it matters in this specific case, not a generic
   "back up first". In the worked example the mutation overwrites the only copy of the timestamps that
   prove the incident was human rather than a bug, and it is also the sole rollback path. Concrete
   stakes get the step done; boilerplate gets it skipped.

7. **Copy-paste-safe commands.** No placeholder that silently succeeds if left unedited. No lazily
   evaluated collection mutated inside its own loop. Qualify ambiguous column names in SQL and ORM
   chains. Batch large mutations with a short pause and a progress indicator so a long-running step
   does not look hung. Assume the operator pastes whole blocks without reading every line, because
   they will. In the HTML only, escape every command and `Expect:` value (`&` as `&amp;`, `<` as
   `&lt;`, `>` as `&gt;`): the copy button copies the rendered text, so an unescaped heredoc,
   redirect or entity-like string copies as something else. The markdown stays raw. Before
   delivering, open the page and confirm each copy button yields exactly the command you wrote.

8. **Access mode up front, loudly.** Any flag or mode whose absence causes a *silent* failure rather
   than an error belongs in step 1 with an explanation of what happens without it. A read-only
   replica that accepts writes and drops them on the floor is the canonical example.

9. **Name where state dies.** Throwaway console pods, ephemeral containers, tmp dirs that vanish on
   exit. If the operator needs to carry an artifact out, say so at the step that produces it, not
   afterwards.

10. **Rollback as real commands.** A section with the actual revert, wired to the snapshot from step
    6. "Restore from the backup" is not a rollback plan; a pasteable block that puts every row back to
    its exact prior state is. Write the snapshot in a form that round-trips without losing precision
    (timestamps with microseconds, not a default serializer that drops them), have the rollback count
    the rows each write touched, and give it its own `Expect:` plus a query proving the revert landed.

11. **"Worth knowing" to close.** Side effects, what comes back on its own, and specifically what will
    *not* self-heal so nobody goes hunting for it later. If a follow-up is time-boxed, put it here with
    its expiry date attached, because a deadline the operator finds out about next week is not a
    deadline. Leave out anything about updating tickets or notifying people. The runbook is the
    procedure; who gets told afterwards changes with every operation and belongs to whoever is running
    it, not to the page.

## Procedures outside production data

The same shape fits any one-off procedure a person follows by hand: a manual test plan, a staged
rollout, a process handed to someone else to run. Where a step is an action rather than a command,
the code block holds the exact action (the menu path, the button, the setting and its value), and
`Expect:` says what the operator should see afterwards: the screen, the status, the confirmation
message. Keep the facts table, the stop gates and the rollback wherever something can go wrong; drop
the snapshot step only when nothing is overwritten or deleted. Don't stretch this into a general
how-to guide: if it will be followed many times by many people, it is documentation, not a runbook.

## Tone

Plain language in the prose, precision in the commands. The operator is competent but context-poor:
they may not have been in the investigation, and they should not need to have been. Every claim in
the page has to stand on its own, so no "as we discussed" and no leftover reasoning from the session
that produced it. Explain what a step does in one line, then get out of the way.

## The page itself

The HTML template follows the OS light or dark setting on its own, and its colors are tokens that
also respond to a `data-theme` attribute on `<html>`. If the html-flair skill is available, add its
toggle and surprise button as that skill describes; the template's tokens already match what it
expects, and `.wrap` is already `position: relative`. Without html-flair, leave the template as it
is: the page follows the OS theme and needs nothing more.

## Delivery

Write both files where the user asks, or to a scratch or working folder if they don't say, and give
both paths. If the environment has a tool that hands files to the user (in Claude Code,
`SendUserFile`), use it in one call: the HTML set to render inline, the markdown as an attachment.
Without one, give the paths, or in the Claude app offer both as downloadable files.

Do not publish either file to a shared or public link by default. Operational runbooks carry real
customer identifiers, internal user IDs, and often the names of the people involved in an incident.
Keep them as local files unless the user explicitly asks for a shareable link.

After delivering, summarize the step sequence in a few lines and call out the two or three things most
likely to go wrong, so the user gets the shape of it without opening the file.

## Worked example

`references/example-restore-deleted-articles.html` restores 184 soft-deleted articles for one
workspace of a fictional publishing app after an admin bulk-deleted them through the UI. It shows the
whole pattern end to end: a facts table that excludes 96 auto-generated digests the workspace owner
did not want back, a snapshot step justified by concrete forensic stakes rather than boilerplate, two
inline gotchas with their mechanisms, and a rollback block wired to the snapshot. Read it before
adapting the template to a new procedure; it is easier to match than to reconstruct from the recipe
alone.

Everything in it is invented: the app, the workspace, the IDs, the counts, the console command. Never
carry an identifier or a number across from the example into a live runbook. Query the real one,
every time.
