"""Cheap slop check for a built page (stdlib only, no model calls). Idea taken from Taste Labs' paper
(arXiv 2612.04369): model-written pages use the same elements as real sites but combine them in fewer
ways, nest shallower, and repeat the same patterns. This is a signal for the agent to look closer, not a verdict.
Numbers below are the paper's reported means for real sites vs LLM pages, used only as soft reference points."""
import re
from collections import Counter
from html.parser import HTMLParser

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
REAL_DEPTH, LLM_DEPTH = 10.65, 5.65

class _P(HTMLParser):
    def __init__(s):
        super().__init__(); s.stack = []; s.max_depth = 0; s.depths = []; s.tags = Counter()
        s.classes = Counter(); s.sigs = Counter(); s.icons = Counter(); s.kids = {}; s.n = 0; s.text = 0; s.skip = 0
    def handle_starttag(s, tag, attrs):
        if tag in ("script", "style"): s.skip += 1
        d = dict(attrs); s.n += 1; s.tags[tag] += 1
        depth = len(s.stack) + 1; s.max_depth = max(s.max_depth, depth); s.depths.append(depth)
        if d.get("class"): s.classes[" ".join(sorted(d["class"].split()))] += 1
        if tag in ("svg", "i", "img", "use"):
            ic = d.get("href") or d.get("xlink:href") or d.get("src") or d.get("data-lucide") or d.get("class")
            if ic: s.icons[ic] += 1
        if s.stack: s.kids.setdefault(len(s.stack), []).append(tag)
        if tag not in VOID: s.stack.append(tag)
    def handle_endtag(s, tag):
        if tag in ("script", "style"): s.skip = max(0, s.skip - 1)
        if tag in s.stack:
            while s.stack and s.stack.pop() != tag: pass
    def handle_data(s, data):
        if not s.skip: s.text += len(data.strip())

def analyze(html):
    p = _P(); p.feed(html)
    mean = round(sum(p.depths) / len(p.depths), 2) if p.depths else 0
    rep = [(c, k) for c, k in p.classes.most_common() if k >= 4]
    top_icon = p.icons.most_common(1)
    flags = []
    if p.max_depth < 8: flags.append(f"max DOM depth {p.max_depth} is shallow (real sites in the paper average {REAL_DEPTH}, LLM pages {LLM_DEPTH})")
    if p.n and len(p.classes) / p.n < 0.25: flags.append("few distinct class sets for the element count: one template repeated")
    card_like = sum(k for c, k in rep)
    if p.n and card_like / p.n > 0.5: flags.append("over half the elements share a class set repeated 4+ times: card-grid sameness")
    if p.icons and top_icon and top_icon[0][1] >= 5 and len(p.icons) <= 3: flags.append("one or two icons repeated 5+ times: a single icon set carries the page")
    if p.text < 400: flags.append("very little text: models write far less content than real pages")
    return {"elements": p.n, "max_depth": p.max_depth, "mean_depth": mean, "distinct_tags": len(p.tags),
            "distinct_class_sets": len(p.classes), "repeated_class_sets": [{"class": c, "count": k} for c, k in rep[:8]],
            "icon_uses": dict(p.icons.most_common(5)), "text_chars": p.text, "flags": flags,
            "verdict": "look closer: " + str(len(flags)) + " slop signal(s)" if flags else "no cheap slop signal (still judge by eye against the bar)"}
