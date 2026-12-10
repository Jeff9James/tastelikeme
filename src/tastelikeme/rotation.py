"""Medium rotation. A gap that survives two passes on the same medium means that medium is not
working for that region, so the next pass must use a medium not yet tried there. Passes are counted
from the gap ledger: every `gap add` can name the region it sits in and the medium that made that
pass (code, photocraft, ai-image). The CLI refuses a third pass on one medium and refuses to waive
an open gap while a medium is still untried for its region, so a remake cannot keep re-tweaking
the same drawing instead of switching.
"""
import re
from .store import read

MEDIA = ("code", "photocraft", "ai-image")
MAX_PASSES = 2  # passes on one medium before the switch is forced

# Common ways an agent names a medium. Unknown names are kept as given, so a medium of your own
# (blender, figma) still counts as its own entry.
ALIASES = {
    "code": "code", "code-to-image": "code", "code to image": "code", "code drawn": "code",
    "code-drawn": "code", "pillow": "code", "pil": "code", "numpy": "code", "svg": "code",
    "html": "code", "canvas": "code", "css": "code", "python": "code",
    "photocraft": "photocraft", "photo craft": "photocraft", "photo-craft": "photocraft",
    "ai": "ai-image", "ai image": "ai-image", "ai-image": "ai-image", "ai gen": "ai-image",
    "ai-gen": "ai-image", "aigen": "ai-image", "ai image gen": "ai-image",
    "ai-image-gen": "ai-image", "image model": "ai-image", "imagen": "ai-image",
}


def _clean(value):
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def medium(value):
    """Canonical medium name (code / photocraft / ai-image), or the given name lowercased."""
    return ALIASES.get(_clean(value), _clean(value))


def region(value):
    """Canonical region key: the part of the piece a gap sits in (the words, the figure's hands)."""
    return _clean(value)


def passes(records):
    """region -> ordered [(piece, medium)], one entry per piece+medium, deduped.

    A pass is one build of a region on one medium, so several gaps in the same region of the same
    piece count as a single pass.
    """
    out = {}
    for r in records:
        if r.get("op") != "gap":
            continue
        reg, med = region(r.get("region")), medium(r.get("medium"))
        if not reg or not med:
            continue
        hist = out.setdefault(reg, [])
        if any(p == r.get("piece") and m == med for p, m in hist):
            continue
        hist.append((r.get("piece"), med))
    return out


def state(hist):
    """How a region's passes stand: which medium it is stuck on, and which media are untried."""
    meds = [m for _, m in hist]
    tried = list(dict.fromkeys(meds))
    last = meds[-1] if meds else None
    run = 0
    for m in reversed(meds):
        if m != last:
            break
        run += 1
    counts = {}
    for m in meds:
        counts[m] = counts.get(m, 0) + 1
    return {"passes": len(hist), "medium": last, "run": run, "stalled": run >= MAX_PASSES,
            "tried": tried, "counts": counts, "untried": [m for m in MEDIA if m not in tried]}


def regions(store):
    """region -> state, in the order regions first appear in the gap ledger."""
    return {reg: state(hist) for reg, hist in passes(read(store.root / "gaps.jsonl")).items()}


def check(store, reg, med):
    """Can this region take another pass on this medium? Returns (allowed, why, state).

    Refused when the region already failed MAX_PASSES passes on that medium, or when the region is
    stalled and the medium asked for was already tried there: the rule is a medium NOT yet tried.
    """
    reg, med = region(reg), medium(med)
    st = state(passes(read(store.root / "gaps.jsonl")).get(reg, []))
    if not st["stalled"]:
        return True, "", st
    if st["untried"]:
        if med == st["medium"]:
            why = (f"region '{reg}' has already failed {st['run']} passes on {med}. That medium is not working: "
                   f"switch to a medium not yet tried for this region ({', '.join(st['untried'])}) and log that pass.")
        elif med in st["tried"]:
            why = (f"region '{reg}' is stalled on {st['medium']} and {med} was already tried there. "
                   f"Use a medium not yet tried for this region ({', '.join(st['untried'])}).")
        else:
            return True, "", st
        return False, why, st
    return True, "", st
