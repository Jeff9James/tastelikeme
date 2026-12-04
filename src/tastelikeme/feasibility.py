"""Medium feasibility: decide, per spec element, whether code alone can draw it or
whether AI image or video generation is the practicable route. Runs BEFORE anything
is generated, so the agent never discovers halfway through that an element needs a
medium it did not plan for. Deterministic signal matching, no model calls; the agent
makes the final call, this makes the decision explicit and early.
Born from the Emmaus lesson (2026-12-04): a spec can pass every completeness check
and still silently require an oil painting that code cannot draw."""
import re
from . import spec as specmod

# Slots that state constraints, not elements to draw. Skipped for medium decisions
# (a keep_out line like "no face" must not read as a request for a realistic face).
SKIP_SLOTS = {"keep_out", "checks"}

# (pattern, why code alone falls short). Matched case-insensitively on slot text.
IMAGE_SIGNALS = [
    (r"oil[- ]paint|\boils\b", "blended brushwork, glazing and varnish are not practicable in code"),
    (r"\bpainterly\b", "painterly rendering needs an image model"),
    (r"\bbaroque\b|\brenaissance\b|\brococo\b|\bneoclassic", "period painting technique is not practicable in code"),
    (r"\bimpressionis|\bwatercolo(u)?r\b|\bgouache\b|\bfresco\b", "wet-media texture is not practicable in code"),
    (r"\bvarnish(ed)?\b|\bglaz(e|ing)\b|\bchiaroscuro\b|\bsfumato\b", "classical paint surface effects are not practicable in code"),
    (r"\bphotograph|\bphoto[- ]?real|\breal[- ]life\b|\blifelike\b", "photographic content needs an image model"),
    (r"\brealistic(ally)?\b", "realistic rendering (anatomy, light, material) is not practicable in code"),
    (r"\bcinematic\b|\bfilm still\b|\bdepth of field\b|\bbokeh\b|\blens flare\b", "camera-optics effects need an image model"),
    (r"\bfabric folds?\b|\bdraped\b|\bdrapery\b", "convincing cloth folds are not practicable in code"),
    (r"\bskin\b|\bfacial features?\b|\bhuman face\b|\brealistic face", "skin and faces need an image model"),
    (r"\bportrait\b", "a likeness needs an image model"),
    (r"\bnatural proportions?\b|\banatomic", "naturalistic anatomy is not practicable in code"),
    (r"\bfur\b|\bhair (strand|detail)|\bsmoke\b|\bfire\b|\bflames?\b|\bwater splash", "fine organic detail is not practicable in code"),
    (r"\b3d render\b|\boctane\b|\bunreal engine\b|\bray[- ]?trac", "3D-rendered looks need an image model"),
]
CODE_SIGNALS = [
    (r"\bflat\b", "flat color is easy in code"),
    (r"\bsilhouette\b|\bcut[- ]?out\b|\bstencil", "silhouettes and cut-outs are easy in code"),
    (r"\bhalftone\b|\bdither", "halftone and dither are easy in code"),
    (r"\bpixel\b|\b8[- ]?bit\b", "pixel art is easy in code"),
    (r"\bmonospace\b|\btypewriter\b|\btypograph|\bstacked (words|text)\b", "type layout is easy in code"),
    (r"\bvector\b|\bgeometric\b|\bgrid\b|\bline art\b|\boutline\b", "geometric and line work is easy in code"),
    (r"\bsolid colou?r\b|\bgradient\b", "solid fills and gradients are easy in code"),
    (r"\bpaper\b|\btorn edge|\bgrain(y)?\b|\bwobble", "paper, torn edges and grain are easy in code"),
    (r"\bcollage\b|\bicon\b|\bglyph\b|\blogo\b", "collage of flat shapes and icons is easy in code"),
]
VIDEO_SIGNALS = [
    (r"\bfootage\b|\blive[- ]action\b|\breal (person|people|actor)", "real footage needs a video model"),
    (r"\btalking head\b|\blip[- ]?sync\b", "a talking person needs a video model"),
    (r"\bcloth (sim|simulation)\b|\bfluid (sim|simulation)\b|\brealistic physics\b", "physical simulation needs a video model"),
    (r"\bhandheld\b|\btracking shot\b|\bdolly\b|\bcrane shot\b", "real camera movement through space needs a video model"),
]

MEDIUM_ORDER = ("video_model", "image_model", "mixed", "code")


def _hits(text, signals):
    out = []
    for pat, why in signals:
        if re.search(pat, text, re.I):
            out.append({"match": re.search(pat, text, re.I).group(0), "why": why})
    return out


def _slot_medium(image_hits, code_hits, video_hits):
    if video_hits:
        return "video_model"
    if image_hits and code_hits:
        return "mixed"
    if image_hits:
        return "image_model"
    return "code"


def analyze(text):
    """Return a per-element medium plan for a spec (or a plain brief)."""
    kind, body = specmod.parse(text)
    if body:
        ordered = [k for k, _, _ in specmod.slots(kind) if k in body]
        ordered += [k for k in body if k not in ordered]
        sections = [(k, body[k]) for k in ordered if body.get(k)]
    else:
        sections = [("brief", text.strip())]
    elements = []
    for slot, slot_text in sections:
        if slot in SKIP_SLOTS:
            continue
        ih, ch, vh = _hits(slot_text, IMAGE_SIGNALS), _hits(slot_text, CODE_SIGNALS), _hits(slot_text, VIDEO_SIGNALS)
        elements.append({
            "slot": slot,
            "medium": _slot_medium(ih, ch, vh),
            "image_signals": ih, "code_signals": ch, "video_signals": vh,
            "excerpt": slot_text[:140],
        })
    meds = {e["medium"] for e in elements}
    if "video_model" in meds:
        overall = "mixed" if len(meds) > 1 else "video_model"
    elif "image_model" in meds or "mixed" in meds:
        overall = "mixed" if ("code" in meds or "mixed" in meds) else "image_model"
    else:
        overall = "code"
    flagged = [e["slot"] for e in elements if e["medium"] in ("image_model", "video_model", "mixed")]
    advice = {
        "code": "No element signals a need for AI generation; code-only is practicable.",
        "image_model": "Code alone is not practicable for this piece. Plan AI image generation for the flagged elements, subject to the user's rules on image models.",
        "video_model": "Code alone is not practicable for this piece. Plan AI video generation for the flagged elements, subject to the user's rules on video models.",
        "mixed": "Split the build: AI-generate the flagged painterly/photographic/real-motion elements, draw the rest in code, then composite. State the split to the user before building and apply their rules on AI generation.",
    }[overall]
    return {"overall": overall, "flagged_slots": flagged, "advice": advice, "elements": elements}


def summary(text):
    """Compact medium verdict for embedding in `spec check` output."""
    r = analyze(text)
    return {"overall": r["overall"], "flagged_slots": r["flagged_slots"], "advice": r["advice"]}


def render(res):
    lines = [f"overall: {res['overall']}" + (f"  (flagged: {', '.join(res['flagged_slots'])})" if res["flagged_slots"] else "")]
    for e in res["elements"]:
        sig = e["video_signals"] or e["image_signals"] or e["code_signals"]
        why = ("; ".join(s["why"] for s in sig[:2])) if sig else "no signals; default code"
        lines.append(f"- [{e['slot']}] {e['medium']}: {why}")
    lines.append(res["advice"])
    return "\n".join(lines)
