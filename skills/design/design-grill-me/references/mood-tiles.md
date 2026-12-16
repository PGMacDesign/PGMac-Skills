# Mood tiles

One standalone HTML page that shows 4 to 6 design directions side by side so a non-designer can
react to pictures. It is a throwaway decision aid, not the design itself, so speed matters more
than polish, but each tile must be good enough that the user reacts to the direction rather than to
sloppiness.

## Page structure

Build the page with `scripts/build_page.py` (run it with `--help` for the fragment format). The
scaffold already provides the grid, the light/dark toggle, per-tile scaling, Replay and autoplay,
so your fragment is only styles, tile markup and optional play functions. The rules below still
apply to what you put in it.

- Title: "<Product> directions". A one-line instruction under it: "React to each: lean in, wince,
  or 'I like a piece of this'."
- A responsive grid: 2 columns on desktop, 1 on phones (16px side gutter, no horizontal scroll).
- The page chrome (background, headings, labels) follows the page's light/dark toggle. **Tile
  interiors do not**: a dark direction stays dark and a light one stays light in both page themes,
  because the tile is showing a design, not part of the page UI. Give each tile its own hard-coded
  palette scoped under its class.
- Load fonts from Google Fonts only (one `<link>` with all families). Inline everything else; no
  external images. Use CSS, SVG, and emoji-free shapes for imagery.

## Tile spec

Each tile is a card with:

1. **Header strip** (page-themed): big letter (A, B, C...), direction name, one line describing it.
2. **Stage** (direction-themed, roughly 16:10 for web/landing/dashboard, a 9:19.5 phone frame for
   mobile): a miniature, real-content composition of *this* product:
   - Web or landing: nav hint, the product name, a headline, a short line, the main action button,
     one visual element that carries the direction (a texture, a big numeral, a dial, a grid of
     tiles, a stripe).
   - Mobile: status bar hint, screen title, the primary content (list, grid, card, chart), the
     primary action, the tab bar if any.
   - Dashboard: header, the primary number or chart (draw it with inline SVG), 2 to 4 secondary
     elements, a table hint.
3. **Recipe strip** (page-themed, small): the 3 to 4 swatches with hex codes, the font pair names,
   and one line naming the layout gesture ("hard left edge, no cards", "everything centered on a
   dial"). This is what lets the user say "A's fonts with C's colors".

Use real content wherever it exists: the product name, its main line, and real records from the
existing product or its data (actual item names, real numbers, real labels). Real data is what
makes the user judge the tile as their product. Use short placeholder copy only where nothing real
exists.

## What makes tiles differ

Vary at least three of these across the set, so no two tiles share more than one:

- Layout gesture: left-aligned editorial, centered monument, asymmetric split, full-bleed type,
  grid of tiles, single object focus, dense tool layout.
- Type: serif display, grotesk, mono, condensed, rounded, a big italic accent.
- Palette temperature and value: dark/light, warm/cool, muted/saturated, one-accent vs. many.
- Surface: flat, paper texture (CSS noise via SVG filter), hard borders, soft shadows, glassy.
- One motion cue (optional): a slow drift, a ticking number, a camera move. Give the stage a
  `data-play` id and a play function; see `motion.md` for what makes motion worth keeping.

Before delivering, look at the set as a whole and ask: if I blurred these, could I tell them apart?
If two collapse into the same shape, redo one.

## Avoid in the tiles themselves

The same AI tells the brief warns against (see `ai-tells.md`): eyebrow labels over every headline,
generic purple/blue gradients, cards inside cards, five font sizes. A tile that's full of tells
makes the user react to the tells instead of the direction.

## Checks before delivery

- Light/dark toggle works and the page chrome is readable in both themes (or, if the user's own
  house style replaced the toggle, its controls work).
- If you have any browser or screenshot tool, open the page once and confirm fonts loaded and no
  tile overflows; a tile with a broken layout poisons the reaction. If you don't, tell the user to
  flag anything that looks broken.
- If you're driving a local browser and it refuses `file://` URLs, serve the folder instead, in
  the background: `python3 -m http.server 8765 --bind 127.0.0.1` from the page's directory (local
  only, nothing leaves the machine), then open `http://127.0.0.1:8765/<page>.html`. Stop the server
  when done. A tab opened in the background may freeze animations and skip scroll-triggered
  autoplay, so check animation end states by script (or bring the tab to the front) rather than
  trusting a stale screenshot.
- If the page renders as an artifact where web fonts are blocked, give every tile a system-font
  fallback stack in the same family (serif, sans, mono) so it still reads as its direction.
- Shown to the user directly if the environment allows (artifact, preview), otherwise the file
  path given.

## Finalist and variant rounds

Finalists: a new fragment through the same scaffold, 1 to 2 directions full width (drop the
`.grid` wrapper), each with a second screen or section (the hero plus one content section, or two
app screens) so the user sees the direction hold up beyond one frame. If the user chose
"animated", the motion runs for real here.

Variants: once a direction is picked, a page of 3 to 4 takes on one screen or element, all in the
chosen direction, each changing one meaningful thing (layout, the signature element, the motion).
Name each variant by what it changes so the user can say "2's layout with 4's animation".
