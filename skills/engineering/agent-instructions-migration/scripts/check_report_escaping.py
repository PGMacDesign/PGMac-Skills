#!/usr/bin/env python3
"""Pre-delivery check for an agent-instructions-migration report.

Every failure this catches is silent in the rendered page, and each ends the same way: the
user decides on one thing and a different thing gets applied.

- Unescaped substitution. Quoted text with angle brackets vanishes from the card, an audited
  file can carry live markup that runs on open, a stray `<!--` hides whole blocks up to the next
  `-->`, and a bare `&` renders as a different character.
- Mismatched finding ids. Radios sharing a `name` are one group, so colliding cards swap the
  user's answers and the tally agrees with the wrong one.
- Misfiled cards. "Safe fixes" sit one "Apply all safe fixes" click from the file, so they hold
  only add cards whose every "In the file now" block appears exactly inside its paired Proposed
  block (after decoding entities; only CRLF is normalized, so an indentation or line-break change
  is a rewrite), or is empty. Keeping the current text verbatim proves nothing is removed, with
  two exceptions refused outright: inserted HTML comment markers (`<!--`, `-->`), which Claude
  Code strips along with what they wrap, and inserted code-fence markers (three backticks or
  `~~~`), which turn a rule into a quoted example. It never proves nothing is softened: an appended "Exception: ..." keeps the rule word for word and
  still relaxes it. Two checks look for that. The inserted text is scanned for common exception,
  permission and retirement phrasing; this is a backstop, it misses loosening worded any other
  way, and every Safe fix still needs reading before Apply all. And the card's own "Now allows"
  value must be exactly "nothing" or "none", with a non-empty "Now refuses" value: the check reads
  the values in their spans, not the line's label. These hold whatever the card's class says,
  because the class is self-assigned. On top of that, owner rules (preferences, guardrails) never
  sit there, no sharpen, delete or weaken may, and a card without a known data-class fails, so
  leaving the attribute off cannot bypass the check.
- Unpaired blocks. A card may carry several anchors (one finding, several places), so every
  "In the file now" block pairs in order with one Proposed block, and every pair is checked, not
  only the first.
- Missing structure. Every bucket heading must be present, and the Findings row's four counts
  must equal the cards under each heading, so a report that found things cannot ship empty.
- Misquotes (with --source). Each "In the file now" block must appear exactly in the audited
  file (CRLF normalized, nothing else), which catches double-escaped text, paraphrase and
  reflowed whitespace.
- Stale revision. The facts block's Revision row must equal a hash of every card's id, class,
  action, heading, location, current and proposed text, and allows/refuses values. The copied
  decision string carries that row, so a decision made on one revision cannot be applied to a
  regenerated report. `--revision` prints the hash to write into the row, and to compare a pasted
  decision string against before applying anything.

The vocabulary (tags, attributes, comments, entities, script and style counts) is derived from
the template, so the template is the one source of truth. That cuts both ways: an edit to the
template widens what this accepts, so review template edits as checker edits.

    python3 check_report_escaping.py <report.html> [--source <audited file>] [--template <path>]
    python3 check_report_escaping.py <report.html> --revision

Exit 0 clean, 1 with the problems listed, 2 on bad arguments.
"""
import argparse
import hashlib
import json
import pathlib
import re
import sys
from collections import Counter
from html.parser import HTMLParser

DEFAULT_TEMPLATE = pathlib.Path(__file__).resolve().parent.parent / "assets" / "report-template.html"
CODE_BLOCK = re.compile(r"<code>(.*?)</code>", re.S)
BARE_DELIM = re.compile(r"[<>]")
SCRIPT_STYLE_COMMENT = re.compile(r"<(script|style)\b[^>]*>.*?</\1>|<!--.*?-->", re.S | re.I)
ENTITY = re.compile(r"&(#\d+;|#x[0-9a-fA-F]+;|[A-Za-z][A-Za-z0-9]*;?)?")
ESCAPED = {"amp;", "lt;", "gt;", "quot;"}
VOID = {"meta", "input", "path", "circle", "br", "img", "link"}

OWNER = {"owner-preference", "owner-guardrail"}
CLASSES = OWNER | {"model-compensation", "off-code-fact", "derivable", "procedure", "addition"}
ACTIONS = {"add", "sharpen", "move-to-enforcement", "move-to-skill", "accuracy", "delete", "weaken"}
OWNER_ACTIONS = {"sharpen", "move-to-enforcement"}
CARD_SECTIONS = {"safe fixes", "needs your call", "move to enforcement", "harness conflicts"}
SECTIONS = CARD_SECTIONS | {"checked and left alone"}
# Common phrasing that relaxes a rule while keeping it verbatim: exceptions, permissions,
# retirements. A backstop, not a guarantee ("for hotfixes, merge immediately" passes it). The
# template's Apply-all handler embeds the same pattern; keep the two identical.
RELAXING_PATTERN = (
    r"\b(?:except(?:ion|ions|ing)?|unless|carve[- ]?outs?|exempt\w*|no longer|retire[sd]?|retiring|"
    r"obsolete|deprecated?|outdated|"
    r"(?:is|are|it's|that's) (?:fine|ok|okay|acceptable|optional|enough|sufficient)|suffices?|sufficient|"
    r"ok(?:ay)? to|feel free\b|"
    r"(?:may|can|are allowed to|is allowed to|are permitted to|is permitted to) (?!not\b|never\b|only\b)\w+|"
    r"permitted|permissible|allowed|counts? as|"
    r"(?<!n't )(?<!not )(?<!never )skip\w*|ignor\w*|bypass\w*|override\w*|"
    r"(?:does not|doesn't|do not|don't|need not|needn't) (?:apply|need|have to|require)|"
    r"not (?:required|needed|necessary|mandatory)|"
    r"optional|relax\w*|waive\w*|instead of|in place of|supersede\w*)\b")
RELAXING = re.compile(RELAXING_PATTERN, re.I)
NOTHING = re.compile(r"(?:nothing|none)\.?", re.I)
# Markers that hide text without removing it: an HTML comment, or a code fence that turns a rule
# into a quoted example. Punctuation, so RELAXING's word boundaries cannot see it.
HIDING = re.compile(r"<!--|-->|```|~~~")


def exact(text):
    """Only CRLF is normalized: indentation and line breaks are part of a rule."""
    return text.replace("\r\n", "\n")


class Walker(HTMLParser):
    """Tracks whether the parser is inside the flair bar or the facts block, because a few
    tags and attributes are legitimate only there."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []

    def inside(self, flag):
        return any(flag in flags for _, flags in self.stack)

    def push(self, tag, attrs):
        classes = (attrs.get("class") or "").split()
        flags = {f for f, c in (("flair", "flair-bar"), ("facts", "facts"), ("tradeoff", "tradeoff"),
                                ("loc", "loc"), ("allows", "allows"), ("refuses", "refuses"))
                 if c in classes}
        if tag == "h2":
            flags.add("h2")
        if tag not in VOID:
            self.stack.append((tag, flags))

    def pop(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return


class Vocab(Walker):
    def __init__(self):
        super().__init__()
        self.tags, self.attrs = set(), set()
        self.flair_tags, self.flair_attrs = set(), set()
        self.comments, self.counts = set(), Counter()

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        self.counts[tag] += 1
        in_flair = self.inside("flair") or "flair-bar" in (d.get("class") or "")
        (self.flair_tags if in_flair else self.tags).add(tag)
        (self.flair_attrs if in_flair else self.attrs).update(d)
        self.push(tag, d)

    def handle_endtag(self, tag):
        self.pop(tag)

    def handle_comment(self, data):
        self.comments.add(data)

    def done(self):
        self.flair_tags -= self.tags
        self.flair_attrs -= self.attrs
        return self


class Structure(Walker):
    def __init__(self, vocab):
        super().__init__()
        self.v = vocab
        self.problems = []
        self.tags = Counter()
        self.fids = []
        self.section = None
        self.h3_text = None
        self.card = None
        self.chip = None
        self.capture = None
        self.headings = set()
        self.per_section = Counter()
        self.dt_text = None
        self.last_dt = None
        self.findings = None
        self.revision_row = None
        self.cards = []
        self.pre_depth = 0
        self.in_code = False
        self.code_closed_in_pre = False

    def handle_starttag(self, tag, attrs):
        self.tags[tag] += 1
        d = dict(attrs)
        v = self.v
        classes = (d.get("class") or "").split()
        in_flair = self.inside("flair") or "flair-bar" in classes
        if tag not in v.tags and not (in_flair and tag in v.flair_tags):
            self.problems.append(f"<{tag}> is not a tag the template uses here: it arrived "
                                 f"through a value that was not escaped")
        for k in d:
            if k not in v.attrs and not (in_flair and k in v.flair_attrs):
                self.problems.append(f"<{tag} {k}=...> is not an attribute the template uses "
                                     f"here. Event handlers and url attributes run on open.")
        if tag == "a":
            href = d.get("href") or ""
            if (not self.inside("facts") or set(d) != {"href"}
                    or not re.fullmatch(r"https://[^\s\"'<>]+", href)):
                self.problems.append(f"<a href={href[:60]!r}>: links belong only in the facts "
                                     f"block, as a lone https:// href")

        # Every h3, not only h3.sec: the Apply-all button walks back to the nearest H3 of any
        # class, so a heading that lost its class must still move the checker's section.
        if tag == "h3":
            self.h3_text = ""
        if tag == "div" and "data-fid" in d:
            self._close_card()
            self.card = {"fid": d["data-fid"], "cls": d.get("data-class"),
                         "act": d.get("data-action"), "section": self.section,
                         "badge": None, "chips": {}, "names": [], "values": [],
                         "now": [], "proposed": [], "tradeoff": False, "h2": "", "loc": "",
                         "allows": None, "refuses": None}
            self.cards.append(self.card)
            self.fids.append(d["data-fid"])
        if self.card is not None:
            if tag == "span" and "id" in classes:
                self.chip = "badge"
                self.card["badge"] = ""
            elif tag == "span" and "chip" in classes and ("cls" in classes or "act" in classes):
                self.chip = "cls" if "cls" in classes else "act"
                self.card["chips"][self.chip] = ""
            if tag == "input":
                self.card["names"].append(d.get("name"))
                self.card["values"].append(d.get("value"))
            if tag == "div" and "tradeoff" in classes:
                self.card["tradeoff"] = True
            for kind in ("allows", "refuses"):
                if tag == "span" and kind in classes and self.inside("tradeoff"):
                    self.card[kind] = self.card[kind] or ""
            for kind in ("now", "proposed"):
                if tag == "pre" and kind in classes:
                    self.card[kind].append("")
                    self.capture = kind
        if tag == "dt" and self.inside("facts"):
            self.dt_text = ""
        if tag == "dd" and self.last_dt == "Findings":
            self.findings = ""
        if tag == "dd" and self.last_dt == "Revision":
            self.revision_row = ""

        if tag == "pre":
            self.pre_depth += 1
            self.code_closed_in_pre = False
        elif self.pre_depth and tag != "code":
            self.problems.append(f"<{tag}> inside a <pre>: only <code> belongs there")
        elif tag == "code" and self.pre_depth:
            self.in_code = True
        self.push(tag, d)

    def handle_endtag(self, tag):
        self.pop(tag)
        if tag == "span":
            self.chip = None
        if tag == "pre":
            self.capture = None
        if tag == "dt" and self.dt_text is not None:
            self.last_dt = " ".join(self.dt_text.split())
            self.dt_text = None
        if tag == "dd" and self.last_dt == "Findings" and self.findings is not None:
            self.last_dt = None
        if tag == "dd" and self.last_dt == "Revision" and self.revision_row is not None:
            self.last_dt = None
        if tag == "h3" and self.h3_text is not None:
            self.section = " ".join(self.h3_text.split()).lower()
            self.headings.add(self.section)
            if self.section not in SECTIONS:
                self.problems.append(f'section heading "{self.section}" is not one of the '
                                     f"template's buckets")
            self.h3_text = None
        if tag == "code":
            self.in_code = False
            if self.pre_depth:
                self.code_closed_in_pre = True
        elif tag == "pre" and self.pre_depth:
            self.pre_depth -= 1
            self.code_closed_in_pre = False

    def handle_comment(self, data):
        if data not in self.v.comments:
            self.problems.append(f"comment not in the template: {' '.join(data.split())[:80]!r}. "
                                 f"An unescaped '<!--' in a value hides everything up to the "
                                 f"next '-->'.")

    def handle_decl(self, decl):
        if decl.lower() != "doctype html":
            self.problems.append(f"declaration <!{decl[:40]}> is not in the template")

    def unknown_decl(self, data):
        self.problems.append(f"markup declaration <![{data[:40]}> is not in the template")

    def handle_pi(self, data):
        self.problems.append(f"processing instruction <?{data[:40]}> is not in the template")

    def handle_data(self, data):
        if self.h3_text is not None:
            self.h3_text += data
        if self.dt_text is not None:
            self.dt_text += data
        if self.last_dt == "Findings" and self.findings is not None:
            self.findings += data
        if self.last_dt == "Revision" and self.revision_row is not None:
            self.revision_row += data
        if self.card is not None and self.capture is not None:
            self.card[self.capture][-1] += data
        if self.card is not None:
            for kind in ("h2", "loc"):
                if self.inside(kind):
                    self.card[kind] += data
            for kind in ("allows", "refuses"):
                if self.inside(kind) and self.card[kind] is not None:
                    self.card[kind] += data
        if self.card is not None and self.chip is not None:
            if self.chip == "badge":
                self.card["badge"] += data
            else:
                self.card["chips"][self.chip] += data
        if self.pre_depth and not self.in_code and self.code_closed_in_pre and data.strip():
            self.problems.append(f"text inside a <pre> but outside its <code>: "
                                 f"{' '.join(data.split())[:80]!r}. A quoted value carried a "
                                 f"closing code tag and ended the block early.")
            self.code_closed_in_pre = False

    def _close_card(self):
        c = self.card
        if c is None:
            return
        fid = c["fid"]
        badge = (c["badge"] or "").strip()
        if badge and badge != fid:
            self.problems.append(f'card {fid}: badge reads "{badge}", data-fid is "{fid}"')
        names = [n for n in c["names"] if n is not None]
        if names and set(names) != {fid}:
            self.problems.append(f"card {fid}: radio name(s) {sorted(set(names))} do not match "
                                 f"data-fid, so this card shares answers with another")
        if len(names) != 2 or set(c["values"]) != {"apply", "skip"}:
            self.problems.append(f"card {fid}: expected two radios valued apply and skip")
        self._check_class(c)
        self.card = None

    def _check_class(self, c):
        fid, cls, act, sec = c["fid"], c["cls"], c["act"], c["section"]
        self.per_section[sec] += 1
        if len(c["now"]) != len(c["proposed"]):
            self.problems.append(f"card {fid}: {len(c['now'])} 'In the file now' block(s) but "
                                 f"{len(c['proposed'])} Proposed block(s); each anchor needs exactly "
                                 f"one Proposed block, in order")
        allows = " ".join((c["allows"] or "").split())
        refuses = " ".join((c["refuses"] or "").split())
        if sec == "safe fixes":
            for i, (raw_now, raw_prop) in enumerate(zip(c["now"], c["proposed"]), 1):
                now, proposed = exact(raw_now), exact(raw_prop)
                if now and now not in proposed:
                    self.problems.append(f"card {fid}: under Safe fixes but its Proposed block {i} "
                                         f"does not contain its current text, so applying it removes "
                                         f"or rewrites existing text. Rewrites belong under Needs "
                                         f"your call.")
                    continue
                inserted = proposed.replace(now, "\n", 1) if now else proposed
                hider = HIDING.search(inserted)
                if hider:
                    self.problems.append(f"card {fid}: under Safe fixes but its inserted text (block "
                                         f"{i}) adds {hider.group(0)!r}. An HTML comment or code "
                                         f"fence hides the rule it wraps while keeping it verbatim "
                                         f"(Claude Code strips HTML comments from CLAUDE.md); this "
                                         f"card belongs under Needs your call.")
                hit = RELAXING.search(" ".join(inserted.split()))
                if hit:
                    self.problems.append(f"card {fid}: under Safe fixes but its inserted text (block "
                                         f"{i}) reads as an exception or retirement ({hit.group(0)!r}). "
                                         f"Keeping the rule verbatim does not stop new text from "
                                         f"softening it; this card belongs under Needs your call.")
            if not NOTHING.fullmatch(allows):
                self.problems.append(f"card {fid}: a Safe fix must allow nothing new, but its 'Now "
                                     f"allows' value reads {allows!r}. Write exactly 'nothing' (or "
                                     f"'none'), or move the card to Needs your call.")
            if not refuses:
                self.problems.append(f"card {fid}: its 'Now refuses' value is empty; say what the "
                                     f"added text refuses, or 'nothing'")
        if cls == "addition" and act != "add":
            self.problems.append(f"card {fid}: the addition class takes only the add action, "
                                 f"not {act!r}")
        if cls in OWNER and act != "move-to-enforcement":
            if not allows or not refuses:
                self.problems.append(f"card {fid}: an {cls} card needs non-empty 'Now allows' and "
                                     f"'Now refuses' values in their spans, not just the label")
            elif cls == "owner-guardrail" and not NOTHING.fullmatch(allows):
                self.problems.append(f"card {fid}: a card that makes a guardrail allow something "
                                     f"new ({allows!r}) is dropped, not proposed")
        if sec not in CARD_SECTIONS:
            self.problems.append(f"card {fid} sits under {sec!r}, which is not a decision bucket")
        if cls not in CLASSES:
            self.problems.append(f"card {fid}: data-class {cls!r} is not a known rule class. "
                                 f"Without one the owner-rule checks cannot run.")
        if act not in ACTIONS:
            self.problems.append(f"card {fid}: data-action {act!r} is not a known action")
        for key, attr in (("cls", cls), ("act", act)):
            shown = " ".join(c["chips"].get(key, "").split())
            if shown != (attr or ""):
                self.problems.append(f"card {fid}: the {key} chip reads {shown!r} but the card "
                                     f"is marked {attr!r}; the user must see the real value")
        if cls in OWNER:
            if sec == "safe fixes":
                self.problems.append(f"card {fid}: an {cls} rule under Safe fixes. Owner rules "
                                     f"are never one 'Apply all safe fixes' click away.")
            if act not in OWNER_ACTIONS:
                self.problems.append(f"card {fid}: {cls} rules only get sharpen or "
                                     f"move-to-enforcement, not {act!r}")
        if act in {"delete", "weaken"} and sec != "needs your call":
            self.problems.append(f"card {fid}: a {act} card under {sec!r}. Deletes and weakens "
                                 f"belong only under Needs your call.")
        if sec == "safe fixes" and act in ACTIONS and act != "add":
            self.problems.append(f"card {fid}: a {act} card under Safe fixes, which holds only add "
                                 f"cards. A sharpen changes what an existing rule means, so it "
                                 f"belongs under Needs your call.")
        if cls == "derivable" and sec == "safe fixes":
            self.problems.append(f"card {fid}: a derivable-from-code card under Safe fixes; it "
                                 f"belongs under Needs your call with the file:line of the fact")
        if (act == "move-to-enforcement") != (sec == "move to enforcement"):
            self.problems.append(f"card {fid}: action {act!r} under {sec!r}. Enforcement moves "
                                 f"have their own section and nothing else goes there.")

    def revision(self):
        def clean(t):
            return " ".join((t or "").split())
        rows = [[c["fid"], c["cls"], c["act"], clean(c["h2"]), clean(c["loc"]),
                 [exact(t) for t in c["now"]], [exact(t) for t in c["proposed"]],
                 clean(c["allows"]), clean(c["refuses"])] for c in self.cards]
        return hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]

    def finish(self):
        self._close_card()
        row = " ".join((self.revision_row or "").split())
        if row != self.revision():
            self.problems.append(f"the Revision row reads {row!r} but the cards hash to "
                                 f"{self.revision()!r}. Write the value --revision prints, after the "
                                 f"last card edit.")
        for s in sorted(SECTIONS - self.headings):
            self.problems.append(f'section "{s}" is missing. Keep every heading; an empty bucket '
                                 f"keeps its heading with no cards.")
        m = re.search(r"(\d+)\s+safe fix(?:es)?\D+?(\d+)\s+needs? your call\D+?(\d+)\s+move to "
                      r"enforcement\D+?(\d+)\s+harness conflicts?", self.findings or "")
        if not m:
            self.problems.append("the Findings row must give four numbers: safe fixes, need your "
                                 "call, move to enforcement, harness conflicts")
        else:
            for n, s in zip(m.groups(), ("safe fixes", "needs your call", "move to enforcement",
                                         "harness conflicts")):
                if int(n) != self.per_section[s]:
                    self.problems.append(f'the Findings row says {n} for "{s}" but the report has '
                                         f"{self.per_section[s]} card(s) there")
        dupes = sorted(f for f, n in Counter(self.fids).items() if n > 1)
        if dupes:
            self.problems.append(f"duplicate data-fid: {dupes}")
        # Equal to the template, not "at most": an unclosed <style> swallows the following
        # <script>, so a shortfall is itself the symptom.
        for tag in ("script", "style"):
            if self.tags[tag] != self.v.counts[tag]:
                self.problems.append(f"{self.tags[tag]} <{tag}> element(s), template has "
                                     f"{self.v.counts[tag]}")


class NowText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.cur = None

    def handle_starttag(self, tag, attrs):
        if tag == "pre" and "now" in (dict(attrs).get("class") or "").split():
            self.cur = ""

    def handle_endtag(self, tag):
        if tag == "pre" and self.cur is not None:
            self.blocks.append(self.cur)
            self.cur = None

    def handle_data(self, data):
        if self.cur is not None:
            self.cur += data


def check(path, template, source):
    tpl = template.read_text(encoding="utf-8")
    vocab = Vocab()
    vocab.feed(tpl)
    vocab.done()
    tpl_entities = {m.group(1) for m in ENTITY.finditer(SCRIPT_STYLE_COMMENT.sub("", tpl))
                    if m.group(1)}
    text = path.read_text(encoding="utf-8", errors="replace")
    failures = []

    blocks = CODE_BLOCK.findall(text)
    if not blocks:
        print(f"{path}: no <code> blocks found, which is not a report this check understands")
        return 1
    for i, block in enumerate(blocks, 1):
        if BARE_DELIM.search(block):
            bad = " ".join(sorted(set(BARE_DELIM.findall(block))))
            failures.append((f"code block {i}", f"bare {bad}", " ".join(block.split())[:120]))

    s = Structure(vocab)
    s.feed(text)
    s.finish()
    for problem in dict.fromkeys(s.problems):
        failures.append(("structure", problem, ""))

    scan = SCRIPT_STYLE_COMMENT.sub("", text)
    for m in ENTITY.finditer(scan):
        ref = m.group(1)
        if ref is None or (ref not in ESCAPED and ref not in tpl_entities and not ref.startswith("#")):
            failures.append(("entities", f"bare & before {scan[m.start():m.start() + 12]!r}",
                             "escape & as &amp; first; a bare & renders as another character"))

    leftover = sorted(set(re.findall(r"\{\{[A-Z_]+\}\}|\bSURPRISE_[A-Z]+\b", text)))
    if leftover:
        failures.append(("placeholders", f"never substituted: {', '.join(leftover)}",
                         "if this is quoted text, escape { as &#123; like the other delimiters"))

    if source is not None:
        src = exact(source.read_text(encoding="utf-8", errors="replace"))
        now = NowText()
        now.feed(text)
        for i, b in enumerate(now.blocks, 1):
            if exact(b) not in src:
                failures.append(("source fidelity",
                                 f'"In the file now" block {i} is not verbatim in {source.name}',
                                 " ".join(b.split())[:120]))

    if not failures:
        print(f"{path}: OK, {len(blocks)} code blocks, {len(s.fids)} cards, ids agree, classes "
              f"and buckets agree, structure matches the template")
        return 0
    print(f"{path}: {len(failures)} problem(s)")
    for where, what, detail in failures:
        print(f"  {where}: {what}")
        if detail:
            print(f"    {detail}")
    print()
    print("Escaping: & to &amp; first, then < to &lt;, > to &gt;, { to &#123;, in every")
    print("substituted value. Ids: badge, data-fid and both radio names are one string.")
    return 1


def main():
    ap = argparse.ArgumentParser(description="Check an agent-instructions-migration report before delivery.")
    ap.add_argument("report")
    ap.add_argument("--template", default=str(DEFAULT_TEMPLATE))
    ap.add_argument("--source", help="the audited file; checks every 'In the file now' quote")
    ap.add_argument("--revision", action="store_true",
                    help="print the report's revision hash and exit, whatever else is wrong")
    a = ap.parse_args()
    if a.revision:
        report = pathlib.Path(a.report)
        if not report.is_file():
            print(f"not a file: {report}")
            return 2
        vocab = Vocab()
        vocab.feed(pathlib.Path(a.template).read_text(encoding="utf-8"))
        vocab.done()
        st = Structure(vocab)
        st.feed(report.read_text(encoding="utf-8", errors="replace"))
        st._close_card()
        print(st.revision())
        return 0
    paths = [pathlib.Path(a.report), pathlib.Path(a.template)]
    if a.source:
        paths.append(pathlib.Path(a.source))
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        print(f"not a file: {', '.join(missing)}")
        return 2
    return check(paths[0], paths[1], paths[2] if a.source else None)


if __name__ == "__main__":
    sys.exit(main())
