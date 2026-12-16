#!/usr/bin/env python3
"""Roll a surprise brief for an html-flair page and record it so the next roll differs.

A model left to choose its own "fun animation" converges on a few favorites (confetti, again).
Rolling mechanic x subject x twist from fixed lists, and refusing recent repeats, is what makes
each new page genuinely different.

History lives at ~/.cache/html-flair/history.jsonl, created on first roll. It sits outside the
skill folder so reinstalling or updating the skill keeps it. If the file can't be read or written
(a read-only or throwaway sandbox), the roll still works; it just can't avoid repeats.
Delete the file to reset.
"""

import argparse
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    HISTORY = Path.home() / ".cache" / "html-flair" / "history.jsonl"
except RuntimeError:  # no resolvable home directory, as in some sandboxes
    HISTORY = None
RULES = Path(__file__).resolve().parent.parent / "references" / "surprise-rules.md"

# How far back a mechanic or subject counts as "recent" and gets excluded.
RECENT_MECHANICS = 6
RECENT_SUBJECTS = 10

MECHANICS = [
    "burst: things explode outward from the button and fall with gravity",
    "physics drop: things tumble from the top, bounce, and briefly pile up along the bottom edge",
    "walker: one creature or object strolls, hops or rolls across the bottom of the page and exits",
    "flock: a group swoops across the screen together with loose, bird-like motion",
    "float-up: things drift upward and sway like bubbles or balloons, popping near the top",
    "rain: a short shower falls across the whole viewport",
    "firework: a shell launches from the button and bursts into a shaped pattern",
    "orbit: things circle the button in rings, then fling off into space",
    "shockwave: concentric ripples expand from the click point, carrying little passengers",
    "constellation: stars appear one by one and connect into a drawing of the subject",
    "flight path: a single traveler flies a looping curve across the page, leaving a fading trail",
    "grow: something sprouts from a screen corner, grows, blooms, then withers away",
    "stampede: a crowd runs across the bottom edge, the stragglers tripping comically",
    "peekaboo: the subject peeks in from a random screen edge, reacts, and ducks back out",
    "kaleidoscope: a symmetric pattern of the subject blooms around the button and spins away",
    "pinball: a single ball of the subject ricochets off the viewport edges a few times",
    "slot machine: three reels spin beside the button and land on a combo",
    "morph: a shape near the button transforms through several forms before dissolving",
    "chain reaction: one falling item hits another, which launches the next, dominoes style",
    "mini-game: a 5-second catch-it or click-it micro game that pops up and scores itself",
]

SUBJECTS = [
    "rubber ducks", "tacos", "rockets", "dinosaurs", "bees", "snowflakes", "planets", "frogs",
    "donuts", "autumn leaves", "octopuses", "friendly ghosts", "tiny robots", "sushi", "cacti",
    "jellyfish", "pixel hearts", "paper cranes", "coffee cups", "penguins", "lightning bolts",
    "origami boats", "shooting stars", "mushrooms", "cats", "hot air balloons", "pizza slices",
    "fireflies", "dice", "whales", "sunflowers", "UFOs", "snails", "cupcakes", "comets",
    "tennis balls", "hedgehogs", "rainbows", "lanterns", "musical notes",
]

TWISTS = [
    "each click escalates: more of them, bigger, a little wilder",
    "a rare variant: roughly 1 in 8 clicks produces a golden or sparkly special one",
    "a secret on the 5th click: something bigger and different happens",
    "it looks different in dark mode than in light mode",
    "a tiny odometer next to the button counts total launches",
    "the subject delivers a one-line speech bubble, different each time",
    "rapid clicks speed it up; a slow click makes it lazy",
    "every click uses a fresh random color palette",
    "the last one hesitates, looks around, then hurries to catch up",
    "a synthesized sound: a short, soft, cheerful chime via Web Audio (quiet, under a second)",
    "gravity is sideways or reversed on alternating clicks",
    "the button itself reacts: it flinches, blushes or does a small spin",
    "no twist: just make the core effect delightful and polished",
]


def load_history():
    if HISTORY is None:
        print("html-flair: no home directory; rolling without history", file=sys.stderr)
        return []
    try:
        text = HISTORY.read_text()
    except FileNotFoundError:
        return []
    except OSError as e:
        print(f"html-flair: can't read history ({e}); rolling without it", file=sys.stderr)
        return []
    rows = []
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and {"mechanic", "subject", "twist"} <= row.keys():
            rows.append(row)
    return rows


def roll(history, rng):
    recent_mech = {h["mechanic"] for h in history[-RECENT_MECHANICS:]}
    recent_subj = {h["subject"] for h in history[-RECENT_SUBJECTS:]}
    seen_combos = {(h["mechanic"], h["subject"], h["twist"]) for h in history}

    mechanics = [m for m in MECHANICS if m not in recent_mech] or MECHANICS
    subjects = [s for s in SUBJECTS if s not in recent_subj] or SUBJECTS

    for _ in range(200):
        pick = (rng.choice(mechanics), rng.choice(subjects), rng.choice(TWISTS))
        if pick not in seen_combos:
            return pick
    return pick


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", default="", help="page path or artifact title, stored in history")
    ap.add_argument("--seed", type=int, help="reproducible roll")
    ap.add_argument("--dry-run", action="store_true", help="roll without recording")
    ap.add_argument("--list", action="store_true", help="show recent history and exit")
    args = ap.parse_args()

    history = load_history()

    if args.list:
        for h in history[-15:]:
            print(f'{h.get("at", "")[:16]}  {h["subject"]:<18} {h["mechanic"].split(":")[0]:<16} {h.get("file", "")}')
        print(f"({len(history)} total, {HISTORY})")
        return

    rng = random.Random(args.seed)
    mechanic, subject, twist = roll(history, rng)
    brief = {
        "mechanic": mechanic,
        "subject": subject,
        "twist": twist,
        "button": f"use an emoji or tiny inline SVG of {subject}; give it a playful title tooltip",
        "rules": str(RULES),
    }

    if not args.dry_run and HISTORY is not None:
        try:
            HISTORY.parent.mkdir(parents=True, exist_ok=True)
            with HISTORY.open("a") as f:
                f.write(json.dumps({
                    "at": datetime.now(timezone.utc).isoformat(),
                    "file": args.file,
                    "mechanic": mechanic,
                    "subject": subject,
                    "twist": twist,
                }) + "\n")
        except OSError as e:
            print(f"html-flair: history not saved ({e}); the next roll may repeat", file=sys.stderr)

    json.dump(brief, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
