---
name: html-flair
description: "Gives every standalone HTML page you make a house style: a sun/moon light-dark toggle plus a surprise button that fires a small animation, different on every new page thanks to a randomizer with no-repeat history. Use whenever you are about to write a standalone HTML file or an HTML artifact of any kind that someone will open in a browser: reports, concept pages, mockups, runbooks, dashboards, explainers, prototypes, hand-built viewers. It layers on top of other skills that produce pages rather than competing with them, so use it alongside them, even when nobody mentions dark mode or animation. Not for HTML that belongs to a product or codebase (app views, ERB, JSX or TSX templates, docs sites, any HTML file committed to a repo), not for email templates, and not for print pieces such as flyers, handouts or cutout cards meant to be printed or exported to PDF."
license: MIT
metadata:
  version: "0.1.0"
  status: "beta"
  claude-app: "yes"
---

# html-flair

Every standalone page gets the same two buttons in the top-right corner of its content column:

- **Theme toggle** (the corner button): a moon in light mode, a sun in dark mode. Two states only,
  no "auto". The first visit follows the OS setting; after that the reader's choice is remembered.
- **Surprise button** (just left of it): one click fires a small, self-contained animation. Every
  new file gets a different one. The variety is the point: a page that repeats last week's
  confetti is a small letdown.

## When this applies

Applies to any HTML someone will open as a page: local files anywhere on disk and HTML artifacts
rendered in a chat or preview pane. It stacks with other skills that produce pages; when one of
them ships its own theme switch, use this toggle instead so there is one consistent control.

Does not apply to HTML that is part of a product or repo: framework views, React components, email
templates (a sun/moon button in a customer email would be a real bug), docs-site pages, test
fixtures. If the file is going to be committed to a repository, skip this skill.

Also skip it for print pieces: pages whose purpose is to be printed or exported to PDF (cutout
cards, flyers, handouts, signs). They are fixed black-on-white designs, and a theme toggle or
animation has nothing to do on paper.

**Editing an existing page:** keep the surprise it already has. Only new files get a new roll. If an
existing page predates this skill and the user asks for changes, add the bar with a fresh roll.

## Steps

1. **Roll the surprise.** Run `scripts/pick_surprise.py` from this skill's folder:
   ```bash
   python3 scripts/pick_surprise.py --file "<page path or artifact title>"
   ```
   It prints a brief (mechanic, subject, twist, button hint) and records it in a history file so
   the next page gets something different. Build what the brief describes; interpret it freely,
   but don't swap it for a favorite. If the brief is truly impossible in context, roll again
   rather than improvising, so the history stays honest.

   Left to choose, a model drifts back to the same few effects, which is why the pick comes from
   a script and not from you. If you can't run Python at all, open the script, read its
   `MECHANICS`, `SUBJECTS` and `TWISTS` lists, and choose one entry from each using numbers from
   an outside source (ask the user for three numbers, for example), skipping anything already used
   in this conversation.

2. **Theme the page with tokens.** Put all page colors in CSS custom properties: light values on
   `:root`, dark values on `:root[data-theme="dark"]`, and the same dark values under
   `@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { ... } }`. That last
   block covers the instant before the script runs and viewers that sandbox or delay scripts.
   Give `body` an explicit background. Check both themes for contrast; muted text and borders are
   where dark mode usually breaks.

3. **Drop in the bar.** Copy the two blocks from `assets/flair.html`. The HEAD block goes in
   `<head>` right after `<meta charset>` and the viewport tag, before any stylesheet: early enough
   that the theme is set before paint (no flash), but after the charset, which browsers only look
   for in the first 1024 bytes.

   The BODY block goes in as the **first child of the page's content column** (the centered
   max-width wrapper, such as `.wrap`), and that container gets `position: relative`. The buttons
   then sit in the top-right corner of the content itself, level with the first line (a pill, a
   title), rather than out in the viewport corner, which on a wide screen is far from anything.
   Line them up with `--flair-top` / `--flair-right` on the container: usually `--flair-right`
   equals the container's horizontal padding, and `--flair-top` centers the 38px buttons on the
   first line. If the page has no content wrapper, paste the block right after `<body>`. The
   buttons scroll with the page, which is deliberate: pinned inside the content column they would
   cover cards and tables while scrolling. Leave about 96px of clear space on the right of the top
   line (pad the header's right side) so nothing sits under them.

   Set the surprise button's emoji or inline SVG, `aria-label`, and `title` from the brief's hint.
   End the surprise button's `title` with "(added by html-flair)" so someone who finds the
   buttons later can tell where they came from.
   If the page has its own surface/text/border tokens, point `--flair-bg`, `--flair-fg` and
   `--flair-border` at them in both themes so the buttons match the page instead of sitting there
   in neutral grey.

4. **Build the surprise** into the `flairSurprise()` function stub, following
   `references/surprise-rules.md`. Read that file before writing the animation; it has the
   constraints that keep the animation from breaking the page, plus implementation patterns.

5. **Verify before delivering.**
   - Run `python3 scripts/verify.py <page.html>` from this skill's folder. It checks the bar, the
     theme tokens, the charset position, leftover placeholders and reduced-motion handling, and
     runs `node --check` on every inline script. Fix every FAIL; judge the WARNs.
   - Read the surprise code once against the rules' checklist: cleans up, capped, reduced-motion
     path. The script can't judge that part.
   - Tell the user where the buttons came from, every time you deliver a page. Many people
     installed this skill as part of a bundle, or forgot they did, and unexplained buttons on a page
     look like a bug. One or two plain sentences, for example: "The two buttons in the top corner
     come from the html-flair skill: one switches light and dark mode, the other is a little
     surprise (try the duck). Want me to leave them off?" Don't spoil what the surprise does.

6. **Respect a no.** If the user says to leave the buttons off, build pages without them for the
   rest of the conversation. If they want it off for good, say how: turn the html-flair skill off
   in the Claude app's skills settings, or in Claude Code run `/plugin` and disable or uninstall
   the plugin that contains it.

## Artifacts and sandboxed viewers

Everything above works inside sandboxed HTML viewers such as chat artifacts: inline scripts only,
no external JS, `localStorage` wrapped in try/catch (it can throw in previews), tokens redefined
for dark mode. If another skill or the environment has its own rules for artifact pages, those
still govern the rest of the page; this skill only adds the corner bar and the surprise.

## Gotchas

- **History only lasts as long as the machine it's on.** On a desktop it persists in
  `~/.cache/html-flair/history.jsonl`. In the Claude app, code runs in a sandbox that doesn't keep
  files between chats, so rolls there are still random draws from the lists but can repeat across
  conversations. If the history can't be written, the script says so on stderr and still prints a
  brief; carry on.
- **Don't reroll on edits.** Rerolling an existing page's surprise each time it's touched burns
  through the history and confuses anyone who already found the old one.

## Files

- `assets/flair.html`: the HEAD and BODY blocks to paste (toggle, icons, persistence, stub).
- `scripts/pick_surprise.py`: the randomizer. Python standard library only, installs nothing, no
  network. Reads and appends to `~/.cache/html-flair/history.jsonl` (created on first roll; delete
  it to reset). `--list` shows recent history, `--seed N` gives a reproducible roll, `--dry-run`
  rolls without recording.
- `scripts/verify.py`: pre-delivery checks (structure, charset, placeholders, JS syntax). Python
  standard library only, installs nothing, no network. Calls `node --check` on each inline script
  when Node.js is already installed (skipped with a warning otherwise), using a temp file it
  deletes afterward.
- `references/surprise-rules.md`: constraints and patterns for the animation.
