# Brief template

Fill every section. Keep it skimmable: the receiving model reads all of it, but the user will
reread it too. Target 150 to 300 lines. Replace every `<...>` with real content; where a `<...>`
line is guidance rather than a slot, delete it after following it.
No em-dashes anywhere in the output.

The skeleton starts below the line.

---

```markdown
# Design brief: <Product name>, <surface, e.g. "landing page" / "iOS app, 3 core screens">

You are designing <surface> for <product>. This brief contains every decision made so far. Follow
the decisions exactly; where something is unspecified, make the bold choice that fits the
direction, not the safe default. Avoid the generic AI-made look: if a choice is what most AI
designs would do, consider whether something more specific to this direction works better.

## 1. The product

- **Name:** <name>
- **What it does (one sentence):** <...>
- **Who it's for, and the moment they use it:** <...>
- **The main action:** <sign up / log a meal / approve a request>, and what happens right after.
- **What it must communicate (in priority order):**
  1. <...>
  2. <...>
  3. <...>
- **Real proof available:** <numbers, logos, testimonials, or "none yet: don't invent any">

## 2. The feeling

In the first five seconds, someone should feel: **<feeling>**.

<Two or three sentences in plain language describing the direction and why it fits this product
and audience.>

## 3. Direction: <direction name>

<One paragraph: the concept, its inspiration source (e.g. "high-end industrial test equipment,
not retro or cartoony"), and how it should show up across the design.>

### Palette

| Role | Hex | Use |
| --- | --- | --- |
| Background | <#...> | <...> |
| Surface | <#...> | <...> |
| Ink (text) | <#...> | <...> |
| Muted text | <#...> | <...> |
| Accent | <#...> | <one job only, e.g. "primary action and nothing else"> |
<add rows only if needed; fewer is better>

<Dark mode: specify the paired values, or state "light only" / "dark only".>

### Typography

- **Display:** <font family, weight>, used for <...>
- **Body:** <font family, weight>, used for <...>
- **Styles:** at most <2 to 4> text styles: <list them with size and weight>.
- <Any rule: "italics only for the one accent word in the headline", "numbers in tabular mono".>

### Layout

- **Core layout rule:** <one checkable constraint, e.g. "hard left edge on a 12-column grid, no
  cards; sections separated by 1px rules and space">
- **Hero / first screen:** <what's on it and how it's arranged>
- **Density and spacing:** <roomy / dense; base spacing unit>
- **Platform conventions:** <web: responsive down to 360px. Mobile: native <iOS/Material>
  components for controls; personality comes from color, type and imagery.>

### Surface, imagery and motion

- **Surface treatment:** <flat / paper grain / powder-coated metal texture / ...>
- **Imagery:** <what images exist or should be generated, in what style; "no stock-photo people">
- **Motion:** <"static" or one rule, e.g. "physical, quick, no bounce; one signature motion on
  the hero dial". Name each motion's job. If there's a signature animation, describe its variety
  as in motion.md: what stays stable per item, the pool of per-visit moves as a small table (move,
  what it looks like, end state), no repeats of recent picks. Text appears all at once unless the
  user chose otherwise. Every animation ends on the finished layout; reduced motion shows that end
  state.>
- **Interaction cues:** <how people know what's clickable, as the user decided, e.g. "neighbor
  stars are links: navy label, underline, arrow on hover">

## 4. Taste notes (the user's own words)

These are direct reactions from the person this is for. Treat them as the strongest signal in this
brief.

**Liked:**
- "<verbatim quote>" (about <direction/element>)

**Disliked:**
- "<verbatim quote>" (about <direction/element>)

**Directions considered and rejected (don't drift back toward these):**
- <name>: <one line on why>

## 5. Structure and content

<Sections of the page, or screens of the app, in order. For each: purpose, what's on it, and its
content. Mark every headline and paragraph:>

### <Section / screen name>
- Purpose: <...>
- Contains: <...>
- Copy: [PLACEHOLDER COPY: rewrite by hand] "<short draft line>"

<Repeat. Keep the list short; fewer sections usually look more premium.>

## 6. Constraints

- <Brand assets that must be used, exactly as given>
- <Accessibility: minimum contrast AA, tap targets 44pt, ...>
- <Tech: framework, component library, output format (HTML, React, SwiftUI, Figma-style
  frames)>
- <Anything that must appear or must not appear>

## 7. Refinement checklist (after the first build, not before)

Build the design first. Then review it against this list. For each item you find, either justify
it in one line or replace it with the alternative. Don't strip things mechanically; some are fine
when they're doing a real job.

- [ ] **Cut what doesn't add value.** For each element, name the job it does. If none, delete it.
      Less on screen usually reads as more premium.
- [ ] Eyebrow labels above headlines: usually delete.
- [ ] Generic background gradients: replace with imagery, texture, or a solid color.
- [ ] Cards around everything, cards in cards: flatten into grids, tiles, or rules.
- [ ] More than 2 fonts or 4 text styles: consolidate.
- [ ] Default hero (text left, graphic right, button under headline): does the direction call for
      something else?
- [ ] Glows, blobs, random highlight colors: remove; one accent, one job.
- [ ] Labels or captions repeating what an image shows: cut.
- [ ] Custom controls where native ones would look better (apps): use native.
- [ ] Shapes or gradients standing in for real imagery: use real or generated images.
<add project-specific checks from the taste notes, e.g. "nothing cartoony or skeuomorphic">

## 8. Copy

All copy in this design is placeholder. It will be rewritten by a human. Keep drafts short and
plain: say what the product does, no metaphors, no clever lines, no walls of text. Leave the
`[PLACEHOLDER COPY]` markers visible in comments or annotations so they're easy to find.

## 9. If your tool can do this

<Paste the appendix from handoff-appendix.md: critic loop, image generation, video generation.
Remove subsections that clearly don't apply (e.g. video for a dashboard).>

## 10. References

Use these as a moodboard for quality and feel, not a target to copy. Where this brief and a
prototype disagree, the brief wins.

**Prototypes from the design session** (open in a browser; animations replay with the Replay
buttons):
- `<slug>-design-references/<page>.html`: <one line: what it shows and which parts were chosen,
  e.g. "variant 1's layout with variant 4's sky">

**Supplied by the user:**
- <screenshot or link>: <one line on what to take from it (feel, color, type)>
<If none: "None provided.">
```
