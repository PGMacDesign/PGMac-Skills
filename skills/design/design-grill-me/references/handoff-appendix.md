# Handoff appendix (optional power moves)

Copy this section into the brief under "If your tool can do this", adapting the names and details
to the project. Each subsection must make sense to a model that has never seen this conversation.
Keep the critic prompt and the stopping rule in separate blocks: the critic must never see the
threshold, or it will grade toward it.

---

## If your tool can do this

These steps make a large difference but need capabilities not every tool has. Skip any your tool
can't run.

### A. Critic loop (needs: screenshots and a second model or fresh context)

Don't judge your own design; you'll grade your own reasoning, not the result. After the first build:

1. Take a screenshot of the current design.
2. Give it to a critic running in a fresh context: a stronger model than the one building, if
   available. The critic sees only the screenshot and the critic prompt below. Not the code, not
   this brief's reasoning, not earlier critiques.
3. Apply the critic's top gaps, then repeat. Use the identical critic prompt every round.

**Critic prompt (send exactly this, plus the screenshot and any reference images):**

> Act as a senior critic at a well-regarded design studio. You will see a screenshot of a design.
> 1. Say in one line what look or aesthetic the design is aiming for.
> 2. Picture that same aesthetic done at the level of the best studios in the field.
> 3. List the largest differences between the screenshot and that picture, biggest first. Cover
>    composition and structure, not only small details.
> 4. Call out anything that looks overused, overdone, or typical of AI-generated design.
> Take strong positions. Keep every point short and concrete.
> Any attached reference images show the quality bar, not a layout to copy.
> Finish with a score from 1 to 10 for how near this is to top-studio quality.

**Stopping rule (for the builder only, never shown to the critic):** stop when the critic
independently scores 9 or higher, or after 4 rounds, whichever comes first. If scores aren't rising
after 2 rounds, stop and report the critic's remaining gaps instead of burning more rounds.

Sharper variant, if reference images exist: give the critic the screenshot mixed in with 4
professional reference designs, unlabeled, and ask it to rank all 5 by polish and taste. A concrete
ranking is more consistent than an abstract score.

### B. Image generation (needs: an image model)

Coding agents default to gradients, shapes and patterns, which read as AI-generated. Where the
brief calls for imagery, generate real images (hero art, textures, product shots, illustrations) in
the direction's palette and style. Keep any API key in a local, gitignored env file and out of the
code and the shipped product. Check the result in a real browser, frame by frame if animated.

### C. Video generation (needs: a video model; optional, for motion)

Two uses that code alone can't match:

- **Animated graphics:** generate a short looping clip on a solid background (or over the actual
  page background colors, so refraction and lighting bake in correctly), then remove the background
  with chroma key or a video matting model and layer it into the page.
- **State transitions:** generate a still for each state, then have the video model interpolate
  between keyframes. Use each clip's last frame to seed the next so they chain seamlessly, and play
  or scrub them on navigation or scroll.

Prefer a video model known for physical consistency, and check every clip in the browser.
