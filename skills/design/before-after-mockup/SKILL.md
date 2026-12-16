---
name: before-after-mockup
description: >-
  Builds a single self-contained HTML page that shows a UI change side by side
  (current, proposed and optionally the intended design) so you can see how it
  will look before any code changes. Works for any platform that renders (web,
  Android, iOS, email) and any change that is hard to picture from words:
  spacing, whitespace, color, contrast, typography, layout, truncation or
  dark-mode behavior. The page has a light/dark switch and a switch that reveals
  invisible details like blank lines, non-breaking spaces and soft line breaks.
  Use when the user wants to see what a visual change will look like, compare
  before and after, preview a spacing, color or layout fix, check that a fix
  matches the design, choose between visual options, or asks "how will this
  render" or "is this going to look right", even if they never say "mockup".
  Not for building the real UI or production code, for exploring a visual
  direction from scratch when nothing exists yet, or for recording or
  screenshotting an app that already runs.
license: MIT
metadata:
  version: "0.1.0"
  status: "beta"
  claude-app: "yes"
---

# Before / After Visual Mockup

Describing a visual change in words is unreliable. "I'll keep the blank lines" may or may not match what the user pictured, and neither of you finds out until the code ships. A throwaway HTML page closes that gap cheaply: it renders the current behavior and the proposed behavior next to each other, styled like the real surface, so the user can approve the look before anyone writes the fix. It is a decision aid, not production code.

It earns its keep when the change is hard to picture: spacing and whitespace, color and contrast, typography, layout shifts, truncation and line clamping, and anything that looks different in light and dark mode.

## Steps

1. **Start from the template.** Copy `assets/template.html` and edit only its three marked blocks: theme tokens, states (columns) and content. The theme switch, reveal switch, column layout and footnote work as they are. If the html-flair skill is available, use its toggle in place of the template's theme switch: delete the template's theme `<label>` (the `#theme` checkbox) and the theme `change` listener near the end of the main script, keeping the rest of that script, so the page has exactly one theme control (both flip `data-theme` on `<html>`, so the theme tokens work unchanged). Keep the reveal switch. Without html-flair, the built-in theme switch is all the page needs.

2. **Keep it one file.** No external CSS, JS, fonts or network requests. It has to open anywhere and survive being passed around as a single file or rendered as an artifact.

3. **Match the real surface.** Fidelity is the whole point, because a mock that doesn't look like the product won't be trusted. Get the real values (font family, size, line height, accent color, corner radius, background) in this order:
   - from the code being changed, if you can read it;
   - otherwise from what the user pastes, uploads or screenshots (styles, design tokens, a design-tool export, a screenshot you can measure);
   - otherwise ask for the few values that matter for this comparison.

   Anything you had to estimate goes in the fidelity footnote. Frame mobile content in a phone-like card.

4. **One column per state.** Two columns (current and proposed) is the minimum. Add a third "intent" column (what the design file, the web version or another source of truth shows) when the goal is to prove the fix reproduces it, and make proposed and intent render identically so the match is obvious. If a real platform difference remains (web paragraph margins, say), keep it and footnote it. Label and color-code each header.

5. **One model, one renderer.** Describe the content once as data, then render every column by passing its state through a single function. Express the difference between states as a transform (`dropEmpty`, `collapseBreaks`, `newColor` and so on). Never hand-write each column's HTML: hand-written columns drift, and a comparison that differs by accident is worse than none.

6. **Define both themes.** Fill in dark and light token sets. The switch flips `data-theme` on `<html>`. This routinely catches problems nobody thought to check: a color that vanishes on white, weak contrast, a border that disappears in dark mode.

7. **Tag the invisible details.** The reveal switch is off by default so the mock looks real. When on, it outlines anything you tagged: wrap blank lines, whitespace runs, non-breaking spaces and trailing spaces in `class="ws"`, and put an empty `<span class="brk"></span>` just before each soft line break's `<br>` (browsers draw nothing on a tagged `<br>` itself). Note that HTML collapses plain spaces, so render whitespace you want to show as `&nbsp;`. This is what lets the user count "did four blank lines become four blank lines?" and trust the answer.

8. **Use the user's real content.** If they gave you JSON, a string, real copy or a screenshot, render that rather than placeholder text. The point is to judge their case.

9. **Write honest fidelity notes.** In the footnote, say where the mock differs from the real platform: paragraph margins, line clamping, font substitution, antialiasing, estimated values. A mock that hides its own gaps misleads.

## Delivery

Show the page rendered, not as source. Where the environment can display HTML (an artifact, a canvas, an inline file preview), use that. Otherwise save it as a `.html` file and tell the user where it is so they can open it in a browser.

With it, say in one or two lines what each column is and which ones should match. Then ask the user to look, try both themes and the reveal switch, and confirm the proposed look before you write any code.

## Worked example

`references/example-paragraph-spacing.html` applies the whole recipe to an invented case. A mobile app renders rich-text posts from an editor's JSON, where blank lines are stored as empty paragraphs and the sign-off uses a soft line break. The app drops the empty paragraphs and collapses the soft break, so multi-section posts run together. The page renders three columns (author intent on web, app today, app with fix) from one model, with two boolean transforms as the only difference between them. Open it when adapting the template to a new case and you want to see the model, transform and column structure end to end.

## Gotchas

- Hand-tuning one column to "look right" breaks the comparison. If a column is wrong, fix the model or the transform.
- Platform text metrics differ from browser defaults. Android and iOS line height and paragraph spacing rarely match the browser's, so set `line-height` and margins explicitly from the real values instead of leaving browser defaults.
- If the proposed and intent columns don't match, say so plainly. That mismatch is a finding, not something to smooth over.
