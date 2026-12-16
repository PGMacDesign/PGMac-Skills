---
name: design-grill-me
description: "Interviews someone who doesn't know what they want visually, shows them rendered mood tiles to react to, and turns their reactions into a Markdown design brief they can paste into any AI design or coding tool (Claude Design, v0, Lovable, Cursor and the like). Use when the user says \"design grill me\", \"help me figure out what this should look like\", \"I'm bad at design\", \"I have no idea what I want it to look like\", \"write me a design prompt or brief\", \"what should I tell the AI designer\", \"help me prompt a design tool\", or wants to avoid the generic AI-made look before building anything with a visual surface: a landing page, marketing site, mobile app screen, dashboard, web app or slide-like page. Use it even if they never say \"brief\". Not for stress-testing a plan or spec that already exists, building a UI whose visual direction is already decided, or rendering a specific before/after change to an existing screen."
license: MIT
metadata:
  version: "0.1.0"
  status: "beta"
  claude-app: "yes"
---

# design-grill-me

The user is not a designer and usually starts with no picture in their head. Asking "what
typography do you want?" gets nothing. What works is the reverse: generate many shallow, genuinely
different directions, show them, and let the user's gut reactions do the steering. Those reactions,
in their own words, are the one ingredient no other user of the same model can supply, which is
what keeps the final design from looking like every other AI design.

The approach adapts ideas from Anshu Chimala's essay "How to turn your AI into a world-class
designer" (Lenny's Newsletter), restated here in this skill's own words.

The output is a brief, not a design. It has to work on a model that has never seen this
conversation, has none of your tools, and may not be Claude at all.

## Interview rules

- **One question at a time, each with your recommended answer.** A non-designer can say "yes" to a
  good default far more easily than invent an answer. The one exception is the gap check before
  Phase 5: those are quick confirm-the-default items, so ask them as one numbered list. Ask in
  plain prose.
- **Never ask for design vocabulary.** Ask about feelings, audiences, things they've seen and liked,
  things that annoy them. Translate their answers into design decisions yourself.
- **Show, don't describe.** Any time a choice is visual, render it (Phase 3) instead of describing
  it in adjectives.
- **Look before asking.** If a question can be answered from files you can read (brand colors in a
  CSS file, an existing app's screens, a logo in a repo, screenshots the user uploaded), use them.
- **The user can say "you pick" at any point.** Pick boldly and say what you picked, in one line.

## Phase 1: Scope

Pin down what is being designed before any aesthetic talk, because a dashboard and a landing page
need different briefs and different questions. Resolve, roughly in this order:

1. **What is it?** Landing page, marketing site, mobile app (iOS, Android, both), dashboard, web
   app, something else. If it's several screens, which 1 to 3 matter most.
2. **Who uses it, and in what moment?** A stressed admin at 9am, a curious visitor from an ad, a
   kid on a tablet. This drives density, tone and contrast.
3. **What should someone feel in the first five seconds?** Offer 3 to 4 concrete feelings to
   choose from ("calm and trustworthy", "fast and a bit cocky", "warm and handmade",
   "precise like a tool"), with your recommendation.
4. **Product facts.** Name, what it does in one sentence, the 2 to 3 things it most needs to say,
   the main action (sign up, log a meal, approve a request). These become the content the designer
   arranges, so get real ones; invented facts produce invented-sounding pages.
5. **Hard constraints.** Existing brand colors or logo, platform conventions to respect (native iOS
   or Material components for apps), accessibility needs, tech stack the output must fit, things
   that must appear.
6. **What exists today.** If there's a current version, ask for screenshots or a URL. Live
   products often sit behind a login or paywall you can't reach, so screenshots are the reliable
   path. Pull real content from it (names, records, numbers, labels) for the tiles: a tile built
   on the product's actual data is judged as the product; one built on lorem ipsum is judged as a
   template.
7. **Taste anchors (optional).** Any app, site, game, magazine, physical object or place they like
   the feel of. Also anything they hate. Both are gold; don't press if they have none.

Once the surface is known, read `references/surface-probes.md` for its extra questions (dashboards
need data density and the primary chart; mobile needs platform and navigation model).

## Phase 2: Discover (go broad on purpose)

Left alone, a model converges on the same handful of safe looks: text on the left, graphic on the
right, purple gradient, cards everywhere. Asking it to "be random" doesn't help because it can only
produce what *sounds* random. Variety has to come from outside the model.

1. **Roll a seed.** Run `scripts/seed.py` (Python standard library only, no network). If you can't
   run Python, `openssl rand -base64 48` works too; with no code execution at all, ask the user to
   mash the keyboard for a line. The point is that the string comes from a real random source, not
   from you. Treat it as private inspiration: look past the surface for subpatterns, numbers,
   letter shapes and rhythms that suggest a palette, a layout gesture or a mood. Don't show it to
   the user or put it in any design.
2. **List 8 to 12 directions, deliberately shallow.** Each is a name plus one line: "Industrial
   Control Panel: switches, labels, warning stripes, machine type." Mix safe-but-good with
   surprising. Pull from the seed, from the user's taste anchors, and from far-away domains (video
   games, interior design, print magazines, packaging, signage, art movements, physical tools).
   Include at least two that sound a bit wrong for the product; those are often the ones that end
   up memorable.
3. **Pick 4 to 6 to render.** Choose for spread, not for your favorites, and tell the user in one
   line which you picked and why the others were cut. Offer to swap any in.

## Phase 3: Visualize (mood tiles)

The user can't judge "Gel Interface" from a sentence; they can judge a picture in two seconds.
Build one standalone HTML page with one tile per direction, following `references/mood-tiles.md`.
The short version:

- Each tile is a small but real composition of *this product* (its name, its main line, its main
  action) in that direction: palette, type pairing, layout gesture, one texture or motion cue.
- Tiles must differ in structure, not just color. Four palette swaps of the same hero layout teach
  the user nothing.
- Each tile is labeled with a letter, the direction name and one line.
- Build with `scripts/build_page.py` (Python standard library only, no network, writes one HTML
  file). You write only a fragment (styles, tiles, optional play functions) and it wraps it in
  `assets/page-template.html`, which already handles scaling each design to its tile, Replay
  buttons, autoplay on scroll, reduced motion and a light/dark toggle. Every later round
  (finalists, variants) reuses it, so pages stay consistent. If you can't run Python, read the
  template and fill its five `{{...}}` slots yourself. If the user has an HTML house style they
  want on every page, pass it via `--head` and `--chrome`; nothing here depends on one.
- Keep each round's fragment and page in one working folder for the session; Phase 5 ships the
  pages the user reacted to alongside the brief.
- Show the page to the user: render it as an artifact or preview where your environment supports
  that, otherwise give the file path and offer to open it in their browser.

## Phase 4: React and narrow

Ask for gut reactions, not ratings: "Which one made you lean in? Which made you wince? Anything you
like a piece of?" Then:

- **Record their words verbatim.** "B feels tacky, too cartoony." "I like how C feels clicky."
  These go into the brief as taste notes, unedited, because the downstream model reads them as the
  user's voice.
- **Hunt for the why.** One follow-up per strong reaction: "What about D felt cheap: the colors,
  the rounded shapes, or the vibe?" This is where a non-designer's taste becomes usable direction.
- **Allow mixing.** "A's type with C's colors" is a perfectly good answer.
- **Before rendering finalists, ask "Should this be animated or static?"** with a recommendation
  for this surface, and render the answer: finalists that move should really move, with Replay.
  Read `references/motion.md` before building any animation; it covers what motion is for, why
  text shouldn't animate in, and how to keep a signature animation from getting repetitive.
- **Sharpen 1 to 2 finalists.** Restate each as concrete decisions (exact colors, named fonts, the
  layout rule, the motion rule) and, if the choice is still open or the mix is non-obvious,
  re-render just the finalists as larger tiles with a second screen each. Choosing a direction
  usually takes one round, two at most; if the user still has no favorite after two, recommend one
  and move on.
- **Raise affordances where they're unusual.** If the design has interactive things that don't
  look like standard controls (map points, tiles, illustrations), ask how people should know they
  can interact: visible link styling, hover discovery, or both. It's the user's call, not a rule.
- **Then go deep on what they care about.** Once a direction is picked, offer variants of any
  single screen or element the user wants to explore (the detail page, the hero, the signature
  animation), as many rounds as they want. This is where vague likes ("the stars are neat") become
  specific decisions. Stop when the user says it's right or a round produces no new reaction.
- **Encourage the scary option.** If a direction made them say "no way that works" but they kept
  looking at it, say so. Ideas that sound terrible at first are often the right track.

### Close the gaps before writing

Before Phase 5, check the brief template against what was actually decided. Anything the template
needs that was never rendered or asked (dark mode, which platforms or breakpoints, empty and error
states for data screens, motion if it never came up) goes to the user as a short batch of
questions, each with your recommendation. Silent defaults here are the decisions the user is most
likely to disagree with later, because they never saw them.

## Phase 5: Write the brief

Write `design-brief-<slug>.md` using `references/brief-template.md` exactly: in the current
working directory if you have one, wherever the user names, or as a downloadable file otherwise.
Its refinement checklist already covers the common tells; skim `references/ai-tells.md` to add
project-specific checks drawn from the taste notes.

What makes a brief work on any model, Claude or not:

- **Decisions, not adjectives.** "Modern, clean, bold" produces generic output from every model.
  "Background #F3EFE6, ink #1B1B1B, one accent #C2410C used only on the primary button; headlines
  in Fraunces 600, body in Inter 400; no cards, content sits on a 12-column grid with a hard left
  edge" produces a specific design. Every aesthetic line in the brief should be checkable.
- **The user's verbatim taste notes travel with it.** Likes and dislikes, quoted.
- **AI tells go in a refinement checklist, not as up-front bans.** Banning every gradient, card and
  label makes models overthink and invent stranger patterns. The checklist tells the downstream
  model to build first, then review against the list and justify or replace each one it finds.
- **Copy is marked placeholder.** AI marketing copy reads like lorem ipsum. Include the real
  product facts from Phase 1 and mark every headline and body block
  `[PLACEHOLDER COPY: rewrite by hand]` so the user knows to replace it.
- **Tool-specific power moves are optional appendices.** The critic loop, image generation and
  video generation only help when the receiving tool can run them; they live in a clearly marked
  "If your tool can do this" section, copied from `references/handoff-appendix.md`.
- **No model names, API keys or tool names from this session in the brief.** Say "a stronger model
  than the one building", not a product name. Keys belong in the user's own environment.
- **No em-dashes in the brief.** Use commas, colons or separate sentences. Downstream models copy
  punctuation habits, and em-dash-heavy copy is itself read as an AI tell.
- **Ship the prototypes with it.** Copy the built pages the user reacted to (directions,
  finalists, any variant rounds) into a `<slug>-design-references/` folder next to the brief, and
  list them in the brief's reference section by relative path with one line each on what they
  show. A design tool that accepts attachments gets to see the motion and layout the words
  describe. Check the copied pages don't point at local paths outside that folder. If you can only
  hand back individual files, offer the brief plus each page as separate downloads.

## Phase 6: Hand off

Give the user the brief (its path, or the file itself if your environment can attach or share
files). Then tell them, in a few lines:

- Paste the whole file as the first message to the design tool. Attach the reference pages (or
  screenshots of them) and any screenshots they supplied alongside it.
- Expect the first result to be close but generic in places. Use the refinement checklist on it:
  point at a specific tell and ask for the alternative.
- Rewrite the placeholder copy by hand before showing it to anyone.
- If the result misses, come back with screenshots; a second round of this interview on the output
  is cheap.

## Gotchas

- **Artifact sandboxes may block web fonts and local storage.** If the tiles render as an artifact
  and the Google Fonts don't load, keep each tile's intended font names in its recipe strip and
  set a system-font fallback stack that preserves the feel (a serif for a serif, a mono for a
  mono), so the user still reacts to the direction. The template already tolerates missing local
  storage.
- **Previews often freeze background animations.** A page opened in a background tab or captured
  as a screenshot may show a mid-animation frame. Judge end states by script or with the tab in
  front, and tell the user to press Replay.
- **A broken tile poisons the reaction.** If you have any browser or screenshot tool, look at the
  page once before showing it. If you don't, ask the user to flag anything that looks broken.

## Files

- `scripts/seed.py`: prints a long random seed string for Phase 2. Standard library only, installs
  nothing, no network.
- `scripts/build_page.py` + `assets/page-template.html`: wrap a fragment into a tile, finalist or
  variant page (scaling, Replay, autoplay, reduced motion, theme toggle). Standard library only,
  installs nothing, no network; run with `--help` for the fragment format. The built page loads
  Google Fonts when opened in a browser, which is a network request from the viewer's browser.
- `references/surface-probes.md`: extra Phase 1 questions per surface.
- `references/mood-tiles.md`: how to build the tile page (structure, tile spec, fonts, checks).
- `references/motion.md`: when and how to animate, variety for signature animations, affordances.
- `references/brief-template.md`: the exact brief skeleton.
- `references/ai-tells.md`: overused patterns with better alternatives, plus restraint and copy
  guidance.
- `references/handoff-appendix.md`: the optional critic-loop, image and video sections for the
  brief.
