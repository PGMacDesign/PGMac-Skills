# Surprise rules

The surprise is a gift on top of a working page. These rules exist so it never costs the page
anything: the content stays readable and clickable, nothing leaks, and it still feels fresh.

## Hard constraints

1. **Never block or move the page.** Draw only inside `#flairStage` (fixed, full-viewport,
   `pointer-events: none`). Don't restyle, reflow, or transform the page's own elements. A surprise
   that wiggles the content is fun once and annoying when the user is trying to read a table.
   Exception for interactive mechanics (mini-games, anything to click): set `pointer-events: auto`
   on the individual targets only, never on the stage, so the rest of the page stays clickable.
2. **Self-contained.** No libraries, fonts, images, or network requests. DOM + CSS, Web Animations
   API (`el.animate`), `<canvas>`, inline SVG and emoji are all fine. Sandboxed artifact viewers
   often block external scripts anyway, and a page should work offline.
3. **Clean up.** Every node you add is removed when its animation ends (`anim.onfinish = () =>
   el.remove()`), and every `requestAnimationFrame` loop or interval stops when nothing is left to
   draw. After the animation, the page should be exactly as it was. The one allowed leftover is a
   twist's small persistent readout (an odometer, a score, a counter): keep it tiny, tucked beside
   or under the buttons inside the stage, never over content.
4. **Bounded.** Mashing the button must not melt the tab: cap live elements (about 150 nodes or
   particles total; drop or recycle the oldest past the cap) and keep a single animation loop, not
   one per click. A burst should finish within about 1.5 to 4 seconds; a mini-game can run up to
   about 8 seconds and must end and score itself without further input.
5. **Re-entrant.** Pressing again mid-animation should add to what's happening (more particles, a
   flurry of extra targets), not restart it or stack a second loop. Guard with a running flag.
6. **Reduced motion.** When `reduceMotion` is true, do a calm version: a fade or a static pop of the
   subject with a short message, no flying, spinning or shaking.
7. **Both themes.** Colors come from theme tokens, `currentColor`, or palettes that read on white
   and on near-black. Check the brief's subject in dark mode, since a dark-grey robot vanishes there.
8. **Sound only when the brief says so**, created on click (browsers block audio before a gesture),
   under a second, gain around 0.1. Never loop.
9. **Size.** Aim for 40 to 120 lines of JS. If it's growing past ~150, simplify the idea.

## Interpreting the brief

The brief is `mechanic + subject + twist`. Treat it as a creative prompt: "physics drop + tacos +
rare variant" can be tacos that tumble from the top and pile up at the bottom, where one in ten is a
golden taco that sparkles. Make it charming rather than literal. Tie the button icon to the subject.

The twist uses `clicks` (a running press count) where it needs state: escalation, secrets on the
5th press, an odometer. Keep twist state inside the closure.

## Patterns that work

**Web Animations particle (simplest, good for bursts, rain, floats):**
```js
function spawn(char, x, y, dx, dy, ms) {
  if (stage.childElementCount > 150) stage.firstElementChild.remove();
  const el = document.createElement('span');
  el.textContent = char;
  el.style.cssText = `position:absolute;left:${x}px;top:${y}px;font-size:24px;will-change:transform`;
  stage.appendChild(el);
  el.animate(
    [{ transform: 'translate(0,0) rotate(0)', opacity: 1 },
     { transform: `translate(${dx}px,${dy}px) rotate(${(Math.random() - .5) * 720}deg)`, opacity: 0 }],
    { duration: ms, easing: 'cubic-bezier(.2,.7,.3,1)' }
  ).onfinish = () => el.remove();
}
```
Origin for effects that come from the button: `document.getElementById('flairSurprise').getBoundingClientRect()`.

**Canvas physics (piles, bounces, flocks, fireworks):** create one `<canvas>` sized to the viewport
(times `devicePixelRatio`) inside the stage on first use; keep bodies in an array; one rAF loop that
exits and clears when the array is empty; remove bodies after a lifetime so piles don't grow forever.

**Walkers (a creature crossing the page):** one absolutely positioned element animated along a path
with keyframes (translate + a small bobbing offset), flipped with `scaleX(-1)` for direction.

**Text effects:** operate on a clone you create in the stage, never on the page's real heading.

## Before delivering

- [ ] Draws only in `#flairStage`; the page looks identical once it finishes (a tiny twist readout excepted)
- [ ] Node/particle cap and a single animation loop that stops; extra presses add, not restart
- [ ] Reduced-motion path exists
- [ ] Legible in both themes
- [ ] No external requests; `node --check` passes
