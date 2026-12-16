#!/usr/bin/env python3
"""Check an html-flair page before delivering it.

Usage: python3 verify.py <page.html>

Exits non-zero if a check fails. Syntax-checks every inline <script> with `node --check`
(skipped with a warning if node isn't installed).
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    path = Path(sys.argv[1]).expanduser()
    raw = path.read_bytes()
    html = raw.decode("utf-8", errors="replace")
    fails, warns = [], []

    def check(ok, msg, warn=False):
        if not ok:
            (warns if warn else fails).append(msg)

    # Browsers only sniff the charset in the first 1024 bytes; the flair HEAD block is big
    # enough to push it out if pasted above the meta tag.
    m = re.search(rb"<meta[^>]+charset", raw, re.I)
    check(m is not None and m.start() < 1024, "<meta charset> missing or not within the first 1024 bytes")

    check('id="flairTheme"' in html, "theme toggle button (#flairTheme) missing")
    check('id="flairSurprise"' in html, "surprise button (#flairSurprise) missing")
    check('id="flairStage"' in html, "surprise stage (#flairStage) missing")
    check("flair-theme" in html and "localStorage" in html, "theme persistence script missing")
    check(':root[data-theme="dark"]' in html, 'no :root[data-theme="dark"] token block for the page')
    check("prefers-reduced-motion" in html, "no reduced-motion handling")
    for placeholder in ("SURPRISE_LABEL", "SURPRISE_HINT", "SURPRISE_ICON", "SURPRISE_IMPLEMENTATION"):
        check(placeholder not in html, f"template placeholder {placeholder} left in the page")

    # Theme script must run before first paint, i.e. before the body starts.
    head_end = html.find("<body")
    theme_init = html.find("flair-theme")
    check(0 <= theme_init < head_end, "theme init script is not in <head> (dark mode will flash)")

    ext = re.findall(r'<script[^>]+src=["\']([^"\']+)', html, re.I)
    check(not ext, f"external scripts present ({', '.join(ext)}); fine only if the page truly needs them", warn=True)
    check("\u2014" not in html, "em-dash character present", warn=True)

    scripts = re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*type=[\"'](?!text/javascript|module)[^\"']*[\"'])[^>]*>(.*?)</script>",
                         html, re.S | re.I)
    node = shutil.which("node")
    if not node:
        warns.append("node not installed; skipped JS syntax check")
    else:
        for i, body in enumerate(scripts, 1):
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
                f.write(body)
            r = subprocess.run([node, "--check", f.name], capture_output=True, text=True)
            Path(f.name).unlink(missing_ok=True)
            err = next((ln for ln in r.stderr.splitlines() if "Error" in ln), r.stderr.strip()[:200])
            check(r.returncode == 0, f"inline script #{i} fails node --check: {err}")

    print(f"{path}: {len(scripts)} inline script(s) checked")
    for w in warns:
        print(f"  WARN  {w}")
    for f_ in fails:
        print(f"  FAIL  {f_}")
    if fails:
        sys.exit(1)
    print("  OK")


if __name__ == "__main__":
    main()
