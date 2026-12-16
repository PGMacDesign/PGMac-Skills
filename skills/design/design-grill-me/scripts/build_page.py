#!/usr/bin/env python3
"""Wrap a content fragment in the shared page scaffold (assets/page-template.html).

Usage:
  build_page.py FRAGMENT OUT --title "Acme directions" \
      [--lede "React to each: lean in, wince, or 'I like a piece of this'."] \
      [--head HEAD_FILE] [--chrome CHROME_FILE]

FRAGMENT holds only what changes between pages, so each round (directions, finalists, variants)
is a new fragment, not a new page:

  <link href="https://fonts.googleapis.com/css2?family=..." rel="stylesheet">
  <style> .dir-a { ... } </style>
  <div class="grid">                      <!-- omit .grid for full-width screens -->
    <section class="item">
      <div class="head"><span class="key">A</span><div><h2>Name</h2><p>One line.</p></div></div>
      <div class="screen">
        <div class="sbar"><span><b>Home</b></span><button class="replay" type="button">Replay</button></div>
        <div class="stage" data-play="a"><div class="canvas dir-a"> ...design... </div></div>
        <div class="recipe">...swatches, fonts, layout gesture...</div>
      </div>
    </section>
  </div>
  <script>
    window.PLAYS = { a: function (canvas) { return [canvas.querySelector('.x').animate([...], { duration: 900, fill: 'both' })]; } };
  </script>

Stages default to a 1200x760 canvas; use data-w="390" data-h="844" plus class "phone" for a phone
screen. A stage without a PLAYS entry is static and its Replay button hides itself.

--head and --chrome are for a user's own HTML house style: HEAD_FILE is injected into <head>,
CHROME_FILE replaces the default light/dark toggle button. Without them the page is fully
self-contained.
"""
import argparse
import html
import pathlib

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "assets" / "page-template.html"
DEFAULT_CHROME = '<button class="theme-toggle" type="button"></button>'


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fragment", type=pathlib.Path)
    ap.add_argument("out", type=pathlib.Path)
    ap.add_argument("--title", required=True, help="page title and H1, a short name")
    ap.add_argument("--lede", default="", help="one line under the title; HTML allowed")
    ap.add_argument("--head", type=pathlib.Path, help="file injected into <head>")
    ap.add_argument("--chrome", type=pathlib.Path, help="file that replaces the theme toggle")
    a = ap.parse_args()

    intro = f"<h1>{html.escape(a.title)}</h1>" + (f"\n<p>{a.lede}</p>" if a.lede else "")
    slots = {
        "{{TITLE}}": html.escape(a.title),
        "{{HEAD}}": a.head.read_text() if a.head else "",
        "{{CHROME}}": a.chrome.read_text() if a.chrome else DEFAULT_CHROME,
        "{{INTRO}}": intro,
        "{{CONTENT}}": a.fragment.read_text(),
    }
    page = TEMPLATE.read_text()
    # Fill CONTENT last so text inside the user's fragment that happens to look like a slot is
    # never rewritten.
    for key in ("{{TITLE}}", "{{HEAD}}", "{{CHROME}}", "{{INTRO}}", "{{CONTENT}}"):
        if key not in page:
            raise SystemExit(f"template is missing slot {key}")
        page = page.replace(key, slots[key], 1)

    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(page)
    print(a.out.resolve())


if __name__ == "__main__":
    main()
