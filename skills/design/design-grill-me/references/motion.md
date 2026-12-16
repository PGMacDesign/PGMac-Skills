# Motion

Read this when a direction has motion in it, or once the user has answered "animated or static?"
with anything other than "static". Motion is where non-designers react most strongly and most
specifically ("feels like a 90s PowerPoint", "gets old fast"), and those reactions only happen if
they see the motion running, so finalists move for real and every animated stage has Replay.

## Ask, don't assume

Ask "Should this be animated or static?" with a recommendation that fits the surface: a tool used
all day leans static with small feedback motion; a landing page or a first-run screen can carry
one signature moment. Avoid "still or alive?" style phrasing, since almost everyone picks the
lively-sounding answer whether or not they want motion.

## Every motion needs a job

The restraint rule in `ai-tells.md` applies to animation too: if you can't name what a motion does for the
person looking at it, cut it. Good jobs:

- **Orient:** show where something came from or where it lives (a panel sliding from its button, a
  camera settling on the selected item in a map).
- **Confirm:** acknowledge an action (a press, a copy, a save).
- **Reward:** one signature moment that makes the product memorable, used once per view, not on
  every element.

Decoration with no job (drifting blobs, everything fading up on scroll) reads as AI-made.

## Text arrives all at once by default

Line-by-line or word-by-word reveals read as dated to most people and slow down reading. Default to
text that is simply there, and let motion live in imagery, illustration, or the one signature
element. If a direction genuinely wants a text reveal, render it and ask; don't slip one in.

## Signature animations need variety

A signature animation that plays identically every visit gets old fast. Build variety in two
layers:

1. **Stable per item.** Traits seeded from the item's id or name (a hash into a small seeded
   random generator): its layout, its arrangement, its "fingerprint". The same item always looks
   like itself, which makes it recognizable.
2. **Fresh per visit.** Each play picks from a curated pool: the move (for example a push in, a
   pull back, a pan, a rotate, a focus pull, a reveal through a mask), its speed and easing, and
   one or two optional extras. Pool entries are designed, not random numbers, so every pick looks
   intentional.
3. **No immediate repeats.** Remember the last few picks (local storage is fine) and skip them.
4. **Optional rare extra.** A small easter egg on roughly 1 in 30 to 50 plays gives returning users
   something to notice.

Vary the move itself, not just its parameters: five variations of the same zoom still feel like one
animation. Every variant ends on the same final frame, so the page always settles into the same
designed state.

For the brief, describe the pool as a table (move, what it looks like, end state) plus the seeding
rule in plain words; don't paste prototype code, since the receiving tool will write its own.

## Affordances are a discussion, not a rule

When a design has interactive elements that don't look like standard controls (stars on a map,
tiles, illustrations), raise how people will know they can interact. Some designers want visible
link styling, some want discovery on hover, some want both. Show the options if it matters, ask,
and write the chosen rule into the brief.

## Reduced motion and end states

Ambient loops (a slow twinkle, a gentle drift) are a legitimate category: keep them subtle enough
to ignore, and stop them under reduced motion. Everything else should end on the finished design
(`fill: 'both'` with the final keyframe being the real layout). Then reduced-motion users,
screenshots, and static exports all show the design rather than a blank mid-animation frame. The
page scaffold jumps play animations to their end and stops CSS animations under
`prefers-reduced-motion`; the brief should require the same.
