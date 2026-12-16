#!/usr/bin/env python3
"""Render a recipe JSON file into print-ready PDFs: a 5x7 two-sided recipe card
and a one-page US Letter recipe.

    python3 render_recipe.py recipe.json --out-dir ./recipes [--only card|page] [--chrome PATH]

Fonts and spacing shrink (down to 70%) to fit a long recipe, or grow (up to
120%) to fill a short one. If
something still doesn't fit, the script exits with status 2 and writes no PDF
for that layout, rather than handing back a page with text cut off. Shorten
`card_ingredients` / `card_steps` (or the main lists) and run it again.

Needs only Python 3 and a Chromium-based browser (Chrome, Chromium, Edge or
Brave). Set CHROME_PATH or pass --chrome if it isn't found automatically.
See references/recipe-json.md for the input format.
"""
import argparse
import html
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
EXPECTED_PAGES = {"card": 2, "page": 1}


def find_chrome(explicit=None):
    candidates = [explicit, os.environ.get("CHROME_PATH")]
    system = platform.system()
    if system == "Darwin":
        for app in ["Google Chrome", "Google Chrome Beta", "Chromium", "Microsoft Edge", "Brave Browser"]:
            candidates.append(f"/Applications/{app}.app/Contents/MacOS/{app}")
            candidates.append(os.path.expanduser(f"~/Applications/{app}.app/Contents/MacOS/{app}"))
    elif system == "Windows":
        for base in [os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")]:
            if not base:
                continue
            candidates += [
                os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
                os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                os.path.join(base, "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
            ]
    for name in ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser", "chrome"]:
        candidates.append(shutil.which(name))
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    sys.exit("No Chromium-based browser found. Install Chrome or Chromium, or set CHROME_PATH / pass --chrome.")


def esc(s):
    return html.escape(str(s), quote=True)


def meta_html(meta):
    if not meta:
        return ""
    cells = "".join(f"<div><b>{esc(k)}</b>{esc(v)}</div>" for k, v in meta[:4])
    return f'<div class="meta">{cells}</div>'


def ingredients_html(groups):
    out = []
    for g in groups:
        if g.get("group"):
            out.append(f'<li class="grp">{esc(g["group"])}</li>')
        for it in g.get("items", []):
            if isinstance(it, str):
                out.append(f"<li>{esc(it)}</li>")
                continue
            qty = f"<b>{esc(it['qty'])}</b> " if it.get("qty") else ""
            out.append(f"<li>{qty}{esc(it.get('item', ''))}</li>")
    return f'<ul class="ing">{"".join(out)}</ul>'


def notes_html(sections):
    out = []
    for s in sections or []:
        if s.get("heading"):
            out.append(f'<div class="sec">{esc(s["heading"])}</div>')
        paras = []
        for it in s.get("items", []):
            if isinstance(it, str):
                paras.append(f"<p>{esc(it)}</p>")
            else:
                lead = f"<b>{esc(it['lead'])}</b> " if it.get("lead") else ""
                paras.append(f"<p>{lead}{esc(it.get('text', ''))}</p>")
        out.append(f'<div class="notes">{"".join(paras)}</div>')
    return "".join(out)


def steps_html(steps):
    lis = []
    for i, st in enumerate(steps, 1):
        if isinstance(st, str):
            st = {"text": st}
        title = f"<h3>{esc(st['title'])}</h3>" if st.get("title") else ""
        lis.append(f'<li><span class="n">{i}</span>{title}<p>{esc(st.get("text", ""))}</p></li>')
    return f'<ol class="steps">{"".join(lis)}</ol>'


def footer_html(r):
    bits = []
    if r.get("source"):
        bits.append(f"Source: {esc(r['source'])}")
    if r.get("estimated_amounts"):
        bits.append("Amounts are estimates; the source didn't give exact quantities.")
    return f'<p class="fine">{" · ".join(bits)}</p>' if bits else ""


def theme_css(theme):
    if not theme:
        return ""
    keys = {"accent": "--accent", "ink": "--ink", "paper": "--paper", "muted": "--muted", "rule": "--rule"}
    decl = "".join(f"{keys[k]}: {v};" for k, v in theme.items() if k in keys and re.fullmatch(r"#[0-9a-fA-F]{3,8}", str(v)))
    return f":root {{ {decl} }}" if decl else ""


def build(kind, r, photos, tpl):
    title = esc(r["title"])
    fill = {"TITLE": title, "THEME": theme_css(r.get("theme")), "META": meta_html(r.get("meta"))}
    if kind == "card":
        hero = photos[0] if photos else None
        notes = notes_html(r.get("card_notes", r.get("notes")))
        if hero:
            right = f'<div><img class="photo" src="{esc(hero)}" alt="">{notes}</div>'
        else:
            # No photo: ingredients take the full width in two columns, notes go below.
            right = f'<div class="solo-notes">{notes}</div>' if notes else ""
        fill.update({
            "P1CLASS": "" if hero else "solo",
            "INGREDIENTS": ingredients_html(r.get("card_ingredients", r["ingredients"])),
            "RIGHT": right,
            "STEPS": steps_html(r.get("card_steps", r["steps"])),
            "FOOTER": footer_html(r),
        })
    else:
        row = ""
        if photos:
            imgs = "".join(f'<img src="{esc(p)}" alt="">' for p in photos[:3])
            row = f'<div class="photos" style="grid-template-columns: repeat({min(len(photos), 3)}, 1fr)">{imgs}</div>'
        notes = notes_html(r.get("notes"))
        fill.update({
            "PHOTOS": row,
            "INGREDIENTS": ingredients_html(r["ingredients"]),
            "NOTES": f'<div class="notes-wrap">{notes}</div>' if notes else "",
            "STEPS": steps_html(r["steps"]),
            "FOOTER": footer_html(r),
        })
    out = tpl
    for k, v in fill.items():
        out = out.replace("{{" + k + "}}", v)
    leftover = re.findall(r"\{\{[A-Z0-9]+\}\}", out)
    if leftover:
        sys.exit(f"Template placeholders left unfilled: {leftover}")
    return out


def chrome_run(chrome, profile, args, timeout=120):
    cmd = [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
           f"--user-data-dir={profile}", "--virtual-time-budget=10000", "--allow-file-access-from-files"] + args
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def count_pages(pdf):
    data = Path(pdf).read_bytes()
    return len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", data))


def slugify(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_") or "Recipe"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("recipe", help="recipe JSON file")
    ap.add_argument("--out-dir", default=".", help="where to write the PDFs (default: current folder)")
    ap.add_argument("--only", choices=["card", "page"], help="render just one layout")
    ap.add_argument("--chrome", help="path to a Chromium-based browser")
    a = ap.parse_args()

    rpath = Path(a.recipe).resolve()
    r = json.loads(rpath.read_text(encoding="utf-8"))
    for key in ("title", "ingredients", "steps"):
        if not r.get(key):
            sys.exit(f"recipe JSON is missing '{key}'")

    photos_src = []
    for p in r.get("photos", []):
        pp = Path(p).expanduser()
        if not pp.is_absolute():
            pp = rpath.parent / pp
        if not pp.is_file():
            sys.exit(f"photo not found: {pp}")
        photos_src.append(pp)

    chrome = find_chrome(a.chrome)
    out_dir = Path(a.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    base = r.get("file_name") or slugify(r["title"])
    targets = {"card": out_dir / f"{base}_Recipe_Card_5x7.pdf", "page": out_dir / f"{base}_Recipe.pdf"}
    kinds = [a.only] if a.only else ["card", "page"]

    failed = False
    with tempfile.TemporaryDirectory(prefix="recipe-build-") as build_dir:
        build_dir = Path(build_dir)
        profile = build_dir / "chrome-profile"
        for asset in ("recipe.css", "fit.js"):
            shutil.copy(ASSETS / asset, build_dir / asset)
        photos = []
        for i, p in enumerate(photos_src):
            name = f"photo{i}{p.suffix.lower()}"
            shutil.copy(p, build_dir / name)
            photos.append(name)

        for kind in kinds:
            html_path = build_dir / f"{kind}.html"
            html_path.write_text(build(kind, r, photos, (ASSETS / f"{kind}.html").read_text(encoding="utf-8")), encoding="utf-8")
            url = html_path.as_uri()

            dom = chrome_run(chrome, profile, ["--dump-dom", url]).stdout
            m_done = re.search(r'data-fit-done="1"', dom)
            m_over = re.search(r'data-overflow="([^"]*)"', dom)
            m_fit = re.search(r'data-fit="([^"]*)"', dom)
            if not m_done:
                print(f"[{kind}] couldn't check the fit: the page's fit script didn't finish in this browser. "
                      f"No PDF written. Try another Chromium-based browser with --chrome.", file=sys.stderr)
                failed = True
                continue
            if m_over and m_over.group(1):
                print(f"[{kind}] DOES NOT FIT: page(s) {m_over.group(1)} still overflow at the smallest size. "
                      f"{'Add shorter card_ingredients / card_steps / card_notes' if kind == 'card' else 'Shorten the ingredients, steps or notes, or use fewer photos'} and rerun. No PDF written.",
                      file=sys.stderr)
                failed = True
                continue

            tmp_pdf = build_dir / f"{kind}.pdf"
            res = chrome_run(chrome, profile, ["--no-pdf-header-footer", f"--print-to-pdf={tmp_pdf}", url])
            if not tmp_pdf.exists():
                print(f"[{kind}] Chrome produced no PDF.\n{res.stderr[-1500:]}", file=sys.stderr)
                failed = True
                continue
            pages = count_pages(tmp_pdf)
            if pages and pages != EXPECTED_PAGES[kind]:
                print(f"[{kind}] expected {EXPECTED_PAGES[kind]} page(s) but got {pages}. No PDF written.", file=sys.stderr)
                failed = True
                continue
            shutil.copy(tmp_pdf, targets[kind])
            scales = m_fit.group(1).split(",") if m_fit else []
            names = ["front", "back"] if kind == "card" else ["page"]
            scale_txt = ", ".join(f"{n} {float(v):.2f}" for n, v in zip(names, scales)) or "unknown"
            print(f"[{kind}] {targets[kind]}  ({pages} page(s); text scale: {scale_txt})")

    sys.exit(2 if failed else 0)


if __name__ == "__main__":
    main()
