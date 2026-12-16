---
name: recipe-printables
description: "Turns a recipe from a cooking video, a recipe link, pasted text or a photo of a handwritten or cookbook page into a clean recipe note plus two print-ready PDFs: a two-sided 5x7 recipe card and a full-page US Letter recipe. Use when someone wants a recipe written up, saved, cleaned up, made printable or turned into a card, even if they never say PDF or card: 'make this a recipe', 'turn this video into a recipe', 'recipe card for this', 'printable version of my grandma's recipe', 'save this recipe to my notes', 'parse this TikTok/reel/YouTube recipe', or a recipe video, screenshot or link shared with 'make a recipe out of it'. Also use it to redo or restyle a recipe card made earlier. Not for meal plans, grocery lists or nutrition math on their own, and not for multi-up cutout sheets or flyers."
license: MIT
metadata:
  version: "0.1.0"
  status: "beta"
  claude-app: "no"
---

# Recipe printables

Turn messy recipe input into three things a cook can use:

1. **A recipe note** (markdown), the editable source of truth.
2. **A 5x7 recipe card**: two pages, front and back, to print double-sided on card stock.
3. **A full-page recipe**: one US Letter page for a binder or the fridge.

Both PDFs come from `scripts/render_recipe.py`, which fills fixed templates, sizes text to fit (70% to 120%), and refuses to write a PDF that would cut text off. The design is settled, so put the effort into getting the recipe right.

## What it needs

- **`scripts/render_recipe.py`** (required for the PDFs): Python 3 standard library plus a Chromium-based browser (Chrome, Chromium, Edge or Brave) run headless. It installs nothing. The only network use is the browser loading two fonts (Poppins, Noto Serif) from Google Fonts; offline, it falls back to Georgia and Helvetica.
- **`scripts/video_frames.py`** (optional, video sources only): needs `ffmpeg` on the PATH or in `FFMPEG_PATH`. Installs nothing, no network.
- **Optional extras**: a Whisper install to transcribe voiceovers, and `pdftoppm` (poppler) to preview PDFs as images.

If the renderer reports that no browser was found, don't try to install one. Write the note anyway, say the PDFs weren't made because no Chromium-based browser was available, and tell the person they can install Chrome or point `CHROME_PATH` at one and ask again.

## 1. Decide where files go

Work out where this person keeps recipes before writing anything:

- If their project instructions, saved preferences or earlier conversation name a recipes folder or a notes app, use it and follow its conventions (frontmatter, file naming, tags).
- Otherwise ask once: "Where should I save recipes? (default: `./recipes/`)".

Put the note and both PDFs in the same folder so the note can link to them. Name the note the way their other notes are named; with no convention, use a lowercase-hyphen slug of the dish (`weeknight-chili.md`). Set `file_name` in recipe.json (for example `Weeknight_Chili`) so you know the PDF names when you write the note's links.

## 2. Get the recipe out of the source

| Source | How |
|---|---|
| Recipe web page | Fetch it. Recipe sites usually carry a JSON-LD `Recipe` block with exact amounts, which beats the prose. Skip the life story. |
| Link that won't fetch (blocked host, login wall, app-only page) | Say which link failed and ask the person to paste the text, or attach the video or a screenshot. Don't route around a host that refuses automated fetches. |
| Video file (reel, TikTok, downloaded clip) | Transcribe the voiceover, then look at frames: on-screen text often has amounts the narration skips. See "Video sources" below. |
| YouTube or other video link | If a transcript skill or tool is available (such as the youtube-qa skill), use it. Otherwise ask the person for one of: the transcript (YouTube's "Show transcript" panel can be copied), the recipe text from the video description, or the video file itself. |
| Photo, scan or screenshot | Read it. For handwriting, list any word you're unsure of and ask, rather than guessing at an ingredient. |
| Pasted text | Use it as is. |

**Amounts.** Keep every amount the source gives, as written ("a healthy pinch" stays a healthy pinch, not grams). When the source gives none, as most short videos don't, fill in standard amounts for a sensible batch size, set `"estimated_amounts": true`, and say so in the note and in your reply. Don't add ingredients that aren't in the source. Tips, substitutions or variations the person adds go in a notes section, in their wording.

**Steps.** Rewrite them as short numbered steps, each with a 2-4 word title ("Make the roux"). Put times and doneness cues in the step ("until fork-tender, about 20 minutes"), because that's what the cook looks for mid-recipe. Prep the source leaves out ("1 green pepper" with no "chopped") can go in the step that uses it.

**Times.** Use the times the source gives. Mark any time you add yourself (prep, total) with `~` ("~15 min").

**Ambiguities.** When an unclear bit would change the dish ("1 can" with no size, "drained" on one can but not the other), write it as given and ask in your reply. Don't silently pick an answer. Asides in the creator's voice can stay or be reworded neutrally ("Fritos, optional"); keep the meaning either way.

## 3. Write the note

Write the note and recipe.json from the same cleaned-up recipe so they match. Use the person's note conventions if they have them; otherwise:

```markdown
# <Dish name>

**Source:** <creator / site / "family recipe"> (<link if any>)
**Serves:** <n>  ·  **Time:** <total> (<active vs waiting split if useful>)
**Printables:** [5x7 card](<file>_Recipe_Card_5x7.pdf) · [full page](<file>_Recipe.pdf)

> Amounts are estimates: the source didn't give quantities.   <- only when true

## Ingredients
- <qty> <ingredient, prep>

## Steps
1. **<Title>.** <text>

## <Notes / Lighter version / Make ahead>
- **<lead>** <text>
```

Note apps that use wiki links can link the PDFs as `[[file.pdf|5x7 card]]` instead.

## 4. Photos

The card has room for one photo (the finished dish works best) and the full page for up to three (prep stages, then the finished dish). In order of preference:

1. Photos the person sends of their own cooking.
2. Frames from the source video (see "Video sources").
3. No photos. Both layouts work without them; don't pad with stock images.

Photos taken from someone else's video or site are fine for the person's own printouts. If they plan to share or publish the PDFs, mention that the photos belong to the original creator.

## 5. Render

Write `recipe.json` (format: `references/recipe-json.md`) next to any photos in a scratch folder (the person doesn't need to keep it), then run:

```bash
python3 <skill-dir>/scripts/render_recipe.py recipe.json --out-dir "<recipes folder>"
```

- The script searches the usual browser install paths on macOS, Windows and Linux. Set `CHROME_PATH` or pass `--chrome` if it doesn't find one.
- Render first with just the main lists. Add `card_ingredients` / `card_steps` / `card_notes` only if the card reports DOES NOT FIT, or its scale drops below about 0.85 and the text would be hard to read. A typical 15-ingredient, 8-step recipe fits without them.
- To shorten a card line, combine two short items into one plain string (`"1 tsp paprika · 1 tbsp bouillon"`) rather than a `{qty, item}` object, which bolds only the first amount.
- It prints the text scale per page (`front 0.94, back 1.00`): below 1 means text shrank to fit, above 1 means a short recipe was enlarged to fill the space.
- Exit status 2 with "DOES NOT FIT" means no PDF was written for that layout. Shorten that layout's text and run it again; never hand over an older PDF.

## 6. Look before handing it over

Render each PDF to an image (`pdftoppm -r 100 -png file.pdf preview`; lower resolutions are too small to spot clipped small text) or open it, and check it yourself: no clipped text, sensible photo crops, the title not wrapping into a lonely last word, nothing marked "estimate" that came from the source. The renderer catches overflow, not ugliness. If no way to view the PDF is available, say so in the reply.

## 7. Reply

Say what you made and where: the note path, both PDF paths, any page whose text scale dropped below about 0.9, whether the amounts are estimates, and any questions about unclear bits of the source. Add a printing tip for the card: 5x7 card stock (or Letter paper, then trim), double-sided, flip on the short edge. Attach the PDFs if the chat supports attachments.

## Video sources

Short cooking videos rarely say amounts out loud, and they bury the useful frames under captions and watermarks. `scripts/video_frames.py` helps with both. Without ffmpeg, skip it: work from the transcript and any screenshots the person sends, and render without photos.

1. **Transcribe.** Extract the audio with `ffmpeg -i video.mp4 -vn -ac 1 -ar 16000 audio.wav`, then use whatever transcriber is installed: `whisper` or `faster-whisper`, or on Apple Silicon `uvx --from mlx-whisper mlx_whisper audio.wav --model mlx-community/whisper-large-v3-turbo --output-format txt` (that one downloads the package and the model on first run). With no transcriber, work from the frames and on-screen text, and say the narration wasn't transcribed.
2. **Survey** with `video_frames.py sheet video.mp4 --out frames/`. Look at the contact sheets to see each step, read any on-screen amounts, and use the caption scores in `key.txt` to find frames without overlay text (score near 0).
3. **Locate overlays** on a chosen frame with `video_frames.py grid video.mp4 --at 12.5 --out grid.png`. The grid lines are every 40 px.
4. **Clean and crop**: `video_frames.py clean video.mp4 --at 12.5 --blank 218:412:44:30 --crop 360:360:60:190 --out step1.jpg`. Use `--blank X:Y:W:H` only for small burned-in caption text; it paints it over from the surrounding pixels and smudges anything bigger. Never blank out a creator's logo, handle or watermark: that marking is their attribution. Crop the shot so it falls outside the frame, pick a different frame, or leave it in.

Phone videos are often only 480-720 px wide. That's enough for the card's photo and the page's photo row, but don't upscale them. Look at the crop after cleaning.
