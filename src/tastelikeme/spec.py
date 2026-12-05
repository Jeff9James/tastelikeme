"""Spec interview: slots, templates and a completeness check. Deterministic, no model calls.
Inspired by the blank-page skill (StewdioAI/stewdio-skills), generalized to any kind of piece."""
import re

# Every kind shares the core slots. Kinds add their own. Each slot: (key, question, measurable)
CORE = [
    ("purpose", "What is it for, who sees it, where does it live (platform, size, medium)?", False),
    ("look", "Name ONE overall look. Point at a real thing (a reference, an era, a medium), not adjectives.", False),
    ("palette", "Which colors, with hex or named colors, and which one dominates (percent)?", True),
    ("subject", "What exactly is the main subject? Who or what, how many, doing what?", False),
    ("composition", "Where does each major element sit, how big is it (percent of width or height)?", True),
    ("text", "Exact words, in what typeface style, what size, where. Write 'none' if no text.", True),
    ("edges", "Edge and texture quality: crisp, torn, grainy, waxy, soft. Per element.", False),
    ("keep_out", "What must NOT appear? Past dislikes go here.", False),
    ("checks", "3 to 7 yes/no checks a stranger could tick on the finished piece.", False),
]
NEWSLOTS = [
    ("outline", "Outlines: none (colour masses only), hairline ink on named details only, or a heavy outline on every shape. Name which elements get lines and give the line weight as a percent of width.", False),
    ("rendering", "Vector-flat (hard edges, no grain) or textured (grain, stipple, misregistration, paper)? Say which, per layer, and the grain size.", False),
    ("palette_share", "Percent of the picture each colour covers, in descending order, and where each sits (for example: sky 12% top-left).", True),
]
KINDS = {
    "generic": [],
    "poster": [
        ("hierarchy", "What is read first, second, third? Name the element and its size.", True),
        ("figure", "Any figure or character: pose, outline shape, proportions, clothing, hands, feet.", True),
        ("paper", "Surface: paper stock, grain, fold lines, ink bleed, print offset.", False),
    ] + NEWSLOTS,
    "image": [
        ("camera", "Viewpoint (front elevation, 3/4 view, top-down, eye level), horizon height as a percent of image height, which way the main planes recede, lens feel, crop, light direction.", True),
        ("figure", "Any figure or character: pose, outline shape, proportions, clothing, hands, feet. Write 'none, 0 people' if there is none.", True),
    ] + NEWSLOTS,
    "video": [
        ("beats", "Numbered beats with seconds. What turns into what? Name the turn.", True),
        ("motion", "Per beat: mechanism of the move, easing, speed. Describe the mechanism, not an adjective.", False),
        ("frame", "Aspect, length, fps, loop or not.", True),
    ],
    "ui": [
        ("layout", "Regions, grid, spacing scale, what sits where.", True),
        ("components", "Each component, its states, its copy.", False),
        ("type", "Typefaces, sizes, weights per role.", True),
    ],
    "writing": [
        ("reader", "Who reads it, what they already know, what they should do after.", False),
        ("structure", "Sections or beats in order, with rough length of each.", True),
        ("voice", "Voice in concrete rules: sentence length, words to use, words banned. Paste a sample if any.", False),
    ],
}
VAGUE = {"nice", "good", "beautiful", "cool", "modern", "clean", "premium", "professional", "interesting", "aesthetic",
         "vibrant", "stunning", "elegant", "high quality", "realistic", "realistically", "better", "something", "etc", "stuff", "similar to", "kind of"}

def slots(kind):
    if kind not in KINDS: raise ValueError(f"unknown kind {kind}; choose from {', '.join(KINDS)}")
    seen, out = set(), []
    for s in CORE[:4] + KINDS[kind] + CORE[4:]:
        if s[0] not in seen: seen.add(s[0]); out.append(s)
    return out

def template(kind, title):
    lines = [f"# Spec: {title}", f"kind: {kind}", ""]
    for key, q, m in slots(kind):
        lines += [f"## {key}", f"<!-- {q} -->", "", ""]
    return "\n".join(lines)

def parse(text):
    kind = (re.search(r"^kind:\s*(\S+)", text, re.M) or [None, "generic"])[1]
    secs, cur = {}, None
    for ln in text.splitlines():
        m = re.match(r"^##\s+(\S+)\s*$", ln)
        if m: cur = m.group(1); secs[cur] = []
        elif cur is not None: secs[cur].append(ln)
    body = {}
    for k, v in secs.items():
        t = "\n".join(v); t = re.sub(r"<!--.*?-->", "", t, flags=re.S).strip()
        body[k] = t
    return kind, body

def check(text):
    """Return (kind, problems). A spec is ready only when problems is empty."""
    kind, body = parse(text)
    probs = []
    for key, q, measurable in slots(kind):
        t = body.get(key, "")
        if not t: probs.append({"slot": key, "problem": "empty", "ask": q}); continue
        if "[?" in t: probs.append({"slot": key, "problem": "open question marker", "ask": "Ask the user, then replace the marker with their answer."})
        low = t.lower()
        hit = sorted(w for w in VAGUE if re.search(r"\b" + re.escape(w) + r"\b", low))
        if hit: probs.append({"slot": key, "problem": "vague words: " + ", ".join(hit), "ask": "Replace each with something measurable or a named reference."})
        if measurable and low != "none" and not re.search(r"\d|#[0-9a-f]{3,6}\b", low):
            probs.append({"slot": key, "problem": "no number, size or hex given", "ask": q})
    checks = body.get("checks", "")
    n = len([l for l in checks.splitlines() if l.strip().lstrip("-*0123456789.) ").strip()])
    if checks and n < 3: probs.append({"slot": "checks", "problem": f"only {n} check(s)", "ask": "Write at least 3 yes/no checks."})
    return kind, probs
