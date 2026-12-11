"""tastelikeme CLI. Dual mode: prompts when a human runs it in a terminal and flags are
missing; strict flags + --json for agents (or pass --non-interactive). The CLI never
loops and never calls a model. The harness owns the loop; this owns state and verbs."""
import argparse, datetime as dt, hashlib, json, re, sys, uuid
from pathlib import Path
from . import __version__, embed, prompts, sources, critic, rotation, spec as specmod, feasibility, slop as slopmod
from .store import Store, home, resolve, discover_canon, now, sid, append, read

def interactive(a):
    return sys.stdin.isatty() and sys.stdout.isatty() and not a.non_interactive and not a.json

def out(a, obj, text=None):
    if a.json:
        print(json.dumps(obj, ensure_ascii=False, indent=2))
    else:
        print(text if text is not None else json.dumps(obj, ensure_ascii=False, indent=2))

STUB_REQUEST = "(not logged: the verdict came before the piece was logged)"


def die(msg, code=2):
    print(f"error: {msg}", file=sys.stderr); sys.exit(code)

def ask(a, val, label, default=None):
    if val is not None: return val
    if interactive(a):
        s = input(f"{label}" + (f" [{default}]" if default else "") + ": ").strip()
        return s or default
    if default is not None: return default
    die(f"missing {label} (pass the flag, or run in a terminal for prompts)")

def store(a, need=True):
    root, _ = resolve(a.home)
    s = Store(root)
    if need and not s.exists():
        canon = discover_canon()
        hint = (f"; the canon store is at {canon}. Pass --home {canon} or set TASTELIKEME_CANON={canon}"
                if canon and canon != s.root else ". Run: tastelikeme init")
        die(f"no taste store at {s.root}{hint}", 1)
    return s

# ---------- embedding helpers ----------
def item_text(it):
    if it.get("description"): return it["description"]
    return " ".join(x for x in (it.get("title"), it.get("text")) if x) or it.get("ref", "")

def active_backend(s):
    state = s.root / "embedding.json"
    if state.exists() and json.loads(state.read_text()).get("backend") == "hash": return "hash"
    return embed.backend()

def vec_for(s, texts):
    """Never mix embedding spaces; pin failed model to hash for this store."""
    state = s.root / "embedding.json"
    pinned = json.loads(state.read_text()).get("backend") if state.exists() else None
    model = "hash" if pinned == "hash" else embed.backend()
    cache = {(r["model"], r["h"]): r["v"] for r in read(s.vec_p)}
    res, missing = {}, []
    for t in dict.fromkeys(texts):
        h = hashlib.sha1(t.encode()).hexdigest()
        if (model, h) in cache: res[t] = cache[(model, h)]
        else: missing.append((t, h))
    if missing:
        if model == "hash":
            used, vs = "hash", [embed._hash_embed(t) for t, _ in missing]
        else:
            used, vs = embed.embed_texts([t for t, _ in missing])
        if used != model:
            state.write_text(json.dumps({"backend": "hash"}))
            print("warning: local model unavailable; using lower-quality hashing for this store", file=sys.stderr)
            return vec_for(s, texts)
        for (t, h), v in zip(missing, vs):
            res[t] = v
            append(s.vec_p, {"model": used, "h": h, "v": [round(x, 5) for x in v]})
    return res

def clusters(s, k=None):
    items = list(s.canon().values())
    if not items: return [], {}
    texts = [item_text(i) for i in items]
    vm = vec_for(s, texts)
    vecs = [vm[t] for t in texts]
    k = k or max(1, min(8, round((len(items) / 2) ** 0.5)))
    assign, cents = embed.kmeans(vecs, k)
    cl = []
    for c in range(len(cents)):
        mem = [i for i in range(len(items)) if assign[i] == c]
        if not mem: continue
        anchor = max(mem, key=lambda i: embed.cos(vecs[i], cents[c]))
        cl.append({"key": "c-" + items[anchor]["id"], "anchor": items[anchor]["id"], "centroid": cents[c],
                   "members": [items[i]["id"] for i in mem]})
    labels = {}
    for r in read(s.root / "labels.jsonl"):
        labels[r["anchor"]] = r["name"]
    for c in cl:
        c["label"] = next((labels[m] for m in c["members"] if m in labels), None)
    return cl, {i["id"]: (items[n], vecs[n]) for n, i in enumerate(items)}

def nearest_cluster(s, cl, text):
    if not cl: return None
    v = vec_for(s, [text])[text]
    return max(cl, key=lambda c: embed.cos(v, c["centroid"])), v

def positive_int(value):
    try: n = int(value)
    except (ValueError, TypeError): raise argparse.ArgumentTypeError("must be a positive integer")
    if n < 1: raise argparse.ArgumentTypeError("must be a positive integer")
    return n

def validate_config(c):
    positive_int(c.get("distill_every", 20))
    cadence = c.get("cadence", "weekly").lower()
    if cadence not in ("daily", "weekly", "monthly", "off", "manual", "none") and not re.fullmatch(r"[1-9]\d*[hdw]", cadence):
        raise ValueError("cadence must be daily, weekly, monthly, off, or a positive interval such as 3d or 12h")

def verdict_progress(s):
    total = sum(r.get("op") == "verdict" for r in read(s.verdicts_p))
    seen = max([r.get("verdicts_seen", 0) for r in s.rubrics() if r.get("cluster") in (None, "global")] or [0])
    return total, seen

# ---------- commands ----------
def cmd_init(a):
    root, source = resolve(a.home)
    s = Store(root)
    canon = discover_canon()
    if canon and canon != s.root and not a.allow_new_store:
        die(f"a canon store already exists at {canon}; refusing to start a second store at {s.root}. "
            f"Run with --home {canon} (or set TASTELIKEME_CANON={canon}) so verdicts, gaps and steps land in the canon. "
            f"For a genuinely new canon of your own, pass --allow-new-store.", 1)
    c = s.config() if s.exists() else {}
    cad = ask(a, a.cadence, "Generation cadence (daily, weekly, 3d, 12h, off)", c.get("cadence", "weekly"))
    c.update(cadence=cad, distill_every=a.distill_every or c.get("distill_every", 20))
    validate_config(c)
    s.init()
    c.setdefault("created", s.config()["created"])
    s.save_config(c)
    out(a, {"ok": True, "root": str(s.root), "config": c}, f"initialized {s.root}\ncadence: {cad}, re-distill every {c['distill_every']} verdicts")

def cmd_config(a):
    s = store(a); c = s.config()
    if a.set:
        k, _, v = a.set.partition("=")
        if k not in ("cadence", "distill_every"): die("settable keys: cadence, distill_every")
        c[k] = positive_int(v) if k == "distill_every" else v
        validate_config(c)
        s.save_config(c)
    out(a, c)

def cmd_ingest(a):
    s = store(a)
    fn = sources.SOURCES.get(a.source) or die(f"unknown source {a.source}; choose from {', '.join(sources.SOURCES)}")
    known = s.canon(); added = 0
    try:
        for it in fn(a.target):
            iid = sid(it["kind"], it["ref"])
            if iid in known: continue
            rec = {"op": "add", "id": iid, **{k: v for k, v in it.items() if v not in (None, "")}}
            append(s.canon_p, rec); known[iid] = rec; added += 1
            s.asset_path(rec, fetch=False)  # copy local images into the store
    except Exception as e:
        if added == 0: die(f"ingest failed: {e}", 1)
        print(f"warning: stopped early: {e}", file=sys.stderr)
    pending = [i for i in s.canon().values() if not i.get("description")]
    result = {"added": added, "total": len(known), "pending_description": len(pending)}
    if pending and not a.no_prompt: result["prompt"] = describe_prompt(pending, a.batch)
    out(a, result, f"added {added} new item(s), canon has {len(known)}, {len(pending)} need a description.")
    if pending and not a.no_prompt and not a.json:
        print("\n" + result["prompt"])

def describe_prompt(pending, batch=25):
    pending = pending[:batch]
    lines = []
    for i in pending:
        t = f"- id={i['id']} kind={i['kind']} ref={i['ref']}"
        if i.get("title"): t += f" title={i['title']!r}"
        if i.get("text"): t += f" text={i['text'][:300]!r}"
        lines.append(t)
    has_img = any(i["kind"] == "image" for i in pending)
    return prompts.DESCRIBE.format(vision=prompts.VISION_IMAGE if has_img else prompts.VISION_TEXT, items="\n".join(lines))

def cmd_prompt(a):
    s = store(a)
    pending = [i for i in s.canon().values() if not i.get("description")]
    if a.json:
        out(a, {"pending": len(pending), "prompt": describe_prompt(pending, a.batch) if pending else None, "items": pending[:a.batch]})
    else:
        print(describe_prompt(pending, a.batch) if pending else "nothing pending: every item has a description.")

def cmd_describe(a):
    s = store(a); canon = s.canon(); n = 0
    pairs = []
    if a.stdin:
        for line in sys.stdin.read().splitlines():
            if line.strip():
                r = json.loads(line)
                if not isinstance(r, dict) or "id" not in r or "description" not in r:
                    raise ValueError("each description line needs id and description")
                pairs.append((r["id"], r["description"]))
    else:
        pairs.append((ask(a, a.id, "item id"), ask(a, a.text, "description")))
    for iid, d in pairs:
        if not isinstance(iid, str) or iid not in canon: raise ValueError(f"unknown item id: {iid}")
        if not isinstance(d, str) or not d.strip(): raise ValueError("description must be a non-empty string")
    for iid, d in pairs:
        append(s.canon_p, {"op": "describe", "id": iid, "description": d}); n += 1
    out(a, {"described": n}, f"saved {n} description(s)")

def cmd_canon(a):
    s = store(a); cl, _ = clusters(s, a.k)
    where = {m: c for c in cl for m in c["members"]}
    items = s.canon().values()
    rows = [{"id": i["id"], "kind": i["kind"], "ref": i["ref"], "described": bool(i.get("description")),
             "cluster": where.get(i["id"], {}).get("key"), "cluster_label": where.get(i["id"], {}).get("label")} for i in items]
    summ = [{"cluster": c["key"], "label": c["label"], "size": len(c["members"]), "anchor": c["anchor"]} for c in cl]
    if a.json: out(a, {"clusters": summ, "items": rows}); return
    print(f"{len(rows)} items, {len(cl)} clusters (emergent, from embeddings; embedder={active_backend(s)})")
    for c in summ:
        print(f"  {c['cluster']}  n={c['size']}  label={c['label'] or '(unlabeled - agent may name it)'}")
    if a.verbose:
        for r in rows: print(f"  {r['id']} {r['kind']:5} {r['cluster']} {r['ref']}")

def cmd_label(a):
    s = store(a); cl, _ = clusters(s)
    c = next((c for c in cl if c["key"] == a.cluster), None) or die(f"unknown cluster {a.cluster}; run: tastelikeme canon")
    append(s.root / "labels.jsonl", {"anchor": c["anchor"], "name": a.name})
    out(a, {"cluster": c["key"], "label": a.name}, f"{c['key']} labeled {a.name!r} (display only, never used for retrieval)")

def gens_due(s):
    cad = (s.config().get("cadence") or "weekly").lower()
    if cad in ("off", "manual", "none"): return {"cadence": cad, "due": False, "reason": "cadence off"}
    m = re.fullmatch(r"(\d+)([hdw])", cad)
    secs = {"daily": 86400, "weekly": 7 * 86400, "monthly": 30 * 86400}.get(cad)
    if m: secs = int(m.group(1)) * {"h": 3600, "d": 86400, "w": 604800}[m.group(2)]
    if not secs: return {"cadence": cad, "due": True, "reason": "unrecognized cadence; treating as due"}
    g = list(s.generations().values())
    if not g: return {"cadence": cad, "due": True, "last": None, "reason": "no generations yet"}
    last = max(dt.datetime.strptime(x["ts"], "%Y-%m-%dT%H:%M:%S%z") for x in g)
    nxt = last + dt.timedelta(seconds=secs)
    return {"cadence": cad, "due": dt.datetime.now(last.tzinfo) >= nxt, "last": last.isoformat(), "next_due": nxt.isoformat()}

def cmd_due(a):
    d = gens_due(store(a)); out(a, d, f"due: {d['due']} (cadence {d['cadence']}" + (f", next {d['next_due']}" if d.get("next_due") else "") + ")")

def exemplars(s, cl, cluster, rvec, n):
    members = set(cluster["members"]) if cluster else set()
    canon = s.canon()
    near = sorted((i for i in canon.values() if i["id"] in members and i.get("description")),
                  key=lambda i: -embed.cos(vec_for(s, [item_text(i)])[item_text(i)], rvec) if rvec else 0)[:n]
    gens = s.generations(); liked, disliked = [], []
    for v in s.verdicts():
        g = gens.get(v["piece"])
        if not g: continue
        gt = g.get("request", "") + " " + (g.get("text") or "")
        gv = vec_for(s, [gt])[gt]
        gc = nearest_cluster(s, cl, gt)
        if cluster and gc and gc[0]["key"] != cluster["key"]: continue
        ex = {"piece": g["id"], "purpose": g.get("purpose"), "request": g.get("request"),
              "content": (g.get("text") or g.get("file"))[:600] if (g.get("text") or g.get("file")) else None,
              "feedback": v.get("feedback"), "aspect": v.get("aspect"), "strength": v.get("strength"), "date": (v.get("ts") or "")[:10], "steps": [x["text"] for x in read(s.steps_p) if x.get("piece") == g["id"]], "sim": embed.cos(gv, rvec) if rvec else 0}
        (liked if v["verdict"] == "up" else disliked).append(ex)
    key = lambda e: (-(e.get("strength") or 3), -e["sim"])  # stronger verdicts first, then nearest
    return near, sorted(liked, key=key)[:n], sorted(disliked, key=key)[:n]

def attach_images(s, b, fetch=True):
    """Resolve real image files for canon exemplars and liked/disliked pieces so a vision-capable
    generator can open them. Adds 'image' to each exemplar plus a flat 'images' list."""
    imgs = []
    canon = s.canon()
    for i in b["canon_nearest"]:
        p = s.asset_path(canon[i["id"]], fetch=fetch) if i["id"] in canon else None
        i["image"] = p
        imgs.append({"role": "canon", "id": i["id"], "path": p})
    for role in ("liked", "disliked"):
        for e in b[role]:
            f = (s.generations().get(e["piece"]) or {}).get("file")
            p = f if f and Path(f).is_file() and Path(f).suffix.lower() in IMG_EXT_CLI else None
            e["image"] = p
            if p: imgs.append({"role": role, "id": e["piece"], "path": p})
    b["images"] = imgs
    return b

IMG_EXT_CLI = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}

def make_brief(s, request, cluster_key, n):
    marker = s.root / "embedding.json"
    before = marker.read_text() if marker.exists() else None
    try: return _make_brief(s, request, cluster_key, n)
    except ValueError:
        after = marker.read_text() if marker.exists() else None
        if before == after: raise
        return _make_brief(s, request, cluster_key, n)

def _make_brief(s, request, cluster_key, n):
    cl, _ = clusters(s)
    cluster, rvec = None, None
    if request and cl:
        cluster, rvec = nearest_cluster(s, cl, request)
    if cluster_key:
        cluster = next((c for c in cl if c["key"] == cluster_key), None) or die(f"unknown cluster {cluster_key}")
    rubrics = s.rubrics()
    scoped = [r for r in rubrics if cluster and r.get("cluster") == cluster["key"]]
    rub = (scoped or [r for r in rubrics if r.get("cluster") in (None, "global")] or [None])[-1]
    total, seen = verdict_progress(s)
    every = s.config().get("distill_every", 20)
    near, liked, disliked = exemplars(s, cl, cluster, rvec, n)
    return {"request": request,
            "cluster": ({"key": cluster["key"], "label": cluster["label"], "size": len(cluster["members"])} if cluster else None),
            "rubric": rub["text"] if rub else None,
            "canon_nearest": [{"id": i["id"], "kind": i["kind"], "ref": i["ref"], "description": i["description"]} for i in near],
            "liked": liked, "disliked": disliked,
            "verdicts_total": total, "verdicts_since_distill": total - seen, "distill_due": (total - seen) >= every}

def render_brief(b):
    L = ["# TASTE BRIEF", f"request: {b['request'] or '(none)'}"]
    c = b["cluster"]
    L.append(f"cluster: {c['key']} ({c['label'] or 'unlabeled'}, {c['size']} canon items)" if c else "cluster: none yet (empty canon)")
    L += ["", "## Rubric", b["rubric"] or "(no rubric yet: judge from the exemplars below)", "", "## Canon exemplars nearest the request"]
    L += [f"- [{i['id']}] {i['description']}" for i in b["canon_nearest"]] or ["(none)"]
    L += ["", "## Liked pieces"] + [f"- [{e['piece']}] {e['request']}: {e['content'] or ''}" for e in b["liked"]] or ["(none)"]
    L += ["", "## Disliked pieces (avoid)"]
    L += [f"- [{e['piece']}] {e['request']}: {e['content'] or ''} | feedback ({e['aspect'] or 'general'}): {e['feedback'] or 'none given'}" for e in b["disliked"]] or ["(none)"]
    shown = [x for x in b.get("images", []) if x.get("path")]
    if shown:
        L += ["", "## LOOK AT THESE IMAGES FIRST (vision-capable generators: open each path before designing)"]
        L += [f"- {x['role']} [{x['id']}] {x['path']}" for x in shown]
    missing = [x for x in b.get("images", []) if x["role"] == "canon" and not x.get("path")]
    if missing:
        L.append("(no image file for: " + ", ".join(x["id"] for x in missing) + "; local file missing or URL dead. Re-ingest the file to attach it.)")
    L.append("\nCRITIC: before delivery run `tastelikeme critic prompt --piece P --target <bar id> --slot S`, give it to an independent agent, then `critic record`. Pass at 8/10; fix ALL gaps; stall rule applies.")
    L.append("\nMEDIUM: log every gap with its region and medium (`gap add --region \"...\" --medium code|photocraft|ai-image`). A gap that survives two passes on one medium must switch to a medium not yet tried for that region.")
    L.append("\nSTYLE STUDY: read .tastelikeme/reference/style_study.md (system, type, texture, bar refs) before designing.")
    L.append(f"\nverdicts since last distill: {b['verdicts_since_distill']}" + ("  -> DISTILL DUE: run `tastelikeme distill`" if b["distill_due"] else ""))
    return "\n".join(L)

def cmd_brief(a):
    s = store(a); b = make_brief(s, a.request, a.cluster, a.n)
    if not a.no_images: attach_images(s, b)
    out(a, b, render_brief(b))

def cmd_assets(a):
    """Backfill: make every canon image available as a local file inside the store."""
    s = store(a); ok = miss = 0; gone = []
    for it in s.canon().values():
        if it.get("kind") != "image": continue
        if s.asset_path(it, fetch=not a.local_only): ok += 1
        else: miss += 1; gone.append(it["id"])
    out(a, {"available": ok, "missing": miss, "missing_ids": gone, "dir": str(s.assets)},
        f"{ok} image(s) in {s.assets}, {miss} unavailable" + (": " + ", ".join(gone[:20]) if gone else ""))

def cmd_next(a):
    s = store(a); b = make_brief(s, a.request, a.cluster, a.n); d = gens_due(s)
    if not a.no_images: attach_images(s, b)
    purpose = a.purpose or "unspecified"
    if a.json:
        out(a, {"due": d, "purpose": purpose, "brief": b, "instructions": [
            "If brief.images has paths, open each image with your vision tool BEFORE generating; the descriptions are summaries, the images are the taste.",
            "Generate the piece using the brief as taste. Purpose is a tag, not a taste category.",
            "Log it: tastelikeme log --request <request> --purpose <purpose> --text <content> | --file <path>",
            "GATE: before showing the user anything run `tastelikeme gap add` for every difference vs the reference (name the region and medium: --region \"...\" --medium code|photocraft|ai-image), then `tastelikeme deliver --piece <id>`. If it refuses, iterate; never send a piece you know is weaker. A gap that survives two passes on one medium switches medium for that region, not a third tweak.", "Ask the user for a verdict, then: tastelikeme verdict --piece <id> --up|--down [--feedback ...]"]}); return
    print(render_brief(b))
    print(f"\n## Generate\npurpose: {purpose}. cadence: {d['cadence']} (due: {d['due']}).")
    print("Make the piece, then run: tastelikeme log --request \"...\" --purpose %s --text \"...\"  (or --file PATH)" % purpose)

def cmd_log(a):
    s = store(a)
    req = ask(a, a.request, "request")
    if not req.strip(): raise ValueError("request must not be empty")
    text = a.text
    if text is None and a.file is None:
        text = ask(a, None, "generated content (text, or use --file for an image path)")
    if a.file is not None and not Path(a.file).expanduser().is_file():
        raise ValueError(f"generated file does not exist: {a.file}")
    pid = a.id or uuid.uuid4().hex[:16]
    prior = s.generations().get(pid)
    if prior is not None and not prior.get("stub"):
        raise ValueError(f"piece id already exists: {pid}")
    if prior is not None and a.file is None:
        a.file = prior.get("file")  # completing a stub: keep whatever it already knew
    append(s.gens_p, {"op": "generation", "id": pid, "request": req, "purpose": a.purpose or "unspecified", "text": text, "file": a.file})
    out(a, {"piece": pid}, f"logged piece {pid}")

def cmd_verdict(a):
    s = store(a); gens = s.generations()
    piece = a.piece
    if piece is None and interactive(a):
        for g in list(gens.values())[-8:]: print(f"  {g['id']}  {g['request'][:60]}")
        piece = ask(a, None, "piece id")
    piece = piece or die("missing --piece")
    unknown = piece not in gens
    vd = "up" if a.up else "down" if a.down else None
    existing = {v["piece"]: v for v in s.verdicts()}
    if vd is None and piece in existing and (a.feedback or a.aspect):
        append(s.verdicts_p, {"op": "amend", "piece": piece, "feedback": a.feedback, "aspect": a.aspect, "strength": a.strength})
        out(a, {"piece": piece, "amended": True}, "feedback saved"); return
    if vd is None:
        if interactive(a): vd = "up" if ask(a, None, "verdict (up/down)").lower().startswith("u") else "down"
        else: die("pass --up or --down")
    fb, asp = a.feedback, a.aspect
    followup = None
    if a.strength is None and not interactive(a):
        res_hint = "no --strength given: record how strong it was (1 mild, 3 clear, 5 huge like or horrible) from the user's own words"
        print("note: " + res_hint, file=sys.stderr)
    if vd == "down" and not (fb or asp):
        if interactive(a):
            asp = input(prompts.FOLLOWUP + " ").strip() or None
            fb = asp
        else:
            followup = prompts.FOLLOWUP
    if unknown:
        # A verdict is the one record that cannot be rebuilt later, so never refuse it over bookkeeping
        # order: write the generation it attaches to, and say so. `log --id <piece>` fills the stub in.
        append(s.gens_p, {"op": "generation", "id": piece, "request": STUB_REQUEST,
                          "purpose": "unspecified", "text": None, "file": None, "stub": True})
        print(f"note: piece {piece} was not in the store; wrote a stub generation so the verdict is not lost. "
              f"Complete it with: tastelikeme log --id {piece} --request \"...\" [--file <path>]", file=sys.stderr)
    rec = {"op": "verdict", "piece": piece, "verdict": vd, "feedback": fb, "aspect": asp}
    if a.strength: rec["strength"] = a.strength  # 1 mild .. 5 huge/love; the verdict's own ts is its date
    if a.quote: rec["quote"] = a.quote
    append(s.verdicts_p, rec)
    total, seen = verdict_progress(s)
    due = total - seen >= s.config().get("distill_every", 20)
    res = {"piece": piece, "verdict": vd, "strength": a.strength, "needs_followup": followup, "verdicts_total": total, "distill_due": due}
    if unknown: res["generation_stub"] = True
    if followup:
        res["how"] = f"Ask the user, then run: tastelikeme verdict --piece {piece} --feedback \"<answer>\" [--aspect palette|layout|pacing|subject|tone]"
    out(a, res, f"verdict {vd} logged for {piece}" + (f"\nASK THE USER: {followup}\nthen: tastelikeme verdict --piece {piece} --feedback \"...\"" if followup else "") + ("\nrubric re-distill is due: tastelikeme distill" if due else ""))

def cmd_distill(a):
    s = store(a); vs = s.verdicts(); gens = s.generations()
    cur = [r for r in s.rubrics() if r.get("cluster", "global") == (a.cluster or "global")]
    checkpoint = max([r.get("verdict_events_seen", r.get("verdicts_seen", 0)) for r in cur] or [0])
    touched = {r["piece"] for r in read(s.verdicts_p)[checkpoint:] if "piece" in r}
    new = vs if a.all else [v for v in vs if v["piece"] in touched]
    if a.cluster:
        cl, _ = clusters(s)
        if not any(c["key"] == a.cluster for c in cl): raise ValueError(f"unknown cluster {a.cluster}")
        selected = []
        for v in new:
            g = gens.get(v["piece"], {})
            match = nearest_cluster(s, cl, g.get("request", "") + " " + (g.get("text") or ""))
            if match and match[0]["key"] == a.cluster: selected.append(v)
        new = selected
    lines = []
    for v in new:
        g = gens.get(v["piece"], {})
        lines.append(f"- {v['verdict'].upper()} [{v['piece']}] request={g.get('request')!r} content={(g.get('text') or g.get('file') or '')[:300]!r} feedback({v.get('aspect') or 'general'})={v.get('feedback') or 'none'} strength={v.get('strength') or 'unrated'} date={(v.get('ts') or '')[:10]}" + ("".join(f"\n    step: {x['text']}" for x in read(s.steps_p) if x.get("piece") == v["piece"]) if v["verdict"] == "up" else ""))
    rub = cur[-1]["text"] if cur else "(none yet)"
    rg = critic.recurring_gaps(s)
    if rg: lines.append("- CRITIC recurring gaps (named in 2+ rounds, make them rules): " + "; ".join(f"{g} x{k}" for g, k in rg))
    p = prompts.DISTILL.format(rubric=rub, verdicts="\n".join(lines) or "(none)", cluster_flag=f"--cluster {a.cluster}" if a.cluster else "")
    out(a, {"new_verdicts": len(new), "prompt": p}, p)

def cmd_rubric(a):
    s = store(a)
    if a.action == "set":
        if a.cluster and not any(c["key"] == a.cluster for c in clusters(s)[0]):
            raise ValueError(f"unknown cluster {a.cluster}")
        text = a.text if a.text is not None else sys.stdin.read()
        if not text.strip(): die("empty rubric")
        append(s.rubric_p, {"cluster": a.cluster or "global", "text": text.strip(), "verdicts_seen": verdict_progress(s)[0], "verdict_events_seen": len(read(s.verdicts_p))})
        out(a, {"ok": True}, "rubric saved")
    else:
        r = [r for r in s.rubrics() if r.get("cluster", "global") == (a.cluster or "global")]
        out(a, r[-1] if r else {"text": None}, r[-1]["text"] if r else "(no rubric yet)")

def cmd_critic(a):
    """Independent critic loop: `prompt` builds the fresh-context judge brief, `record` stores its verdict, `show` lists rounds."""
    s = store(a); slot = a.slot or "default"
    if a.action == "prompt":
        if not (a.piece and a.target): die("critic prompt needs --piece and --target (canon id or image path)")
        g = s.generations().get(a.piece) or die(f"unknown piece {a.piece}; log it first", 1)
        pp = g.get("file")
        if not pp or not Path(pp).is_file(): die("piece has no image file to judge; log it with --file", 1)
        canon = s.canon(); tp = a.target
        if a.target in canon: tp = s.asset_path(canon[a.target]) or die(f"no image file for canon {a.target}", 1)
        elif not Path(a.target).is_file(): die(f"target not found: {a.target}", 1)
        rnd, p = critic.judge_prompt(s, a.piece, tp, pp, slot)
        out(a, {"round": rnd, "slot": slot, "piece_path": pp, "target_path": tp, "prompt": p,
                "how": "Give prompt + both images to an INDEPENDENT fresh-context agent. Never judge your own piece."}, p)
    elif a.action == "record":
        if not (a.piece and a.scores): die("critic record needs --piece and --scores (JSON)")
        if a.piece not in s.generations(): die(f"unknown piece {a.piece}", 1)
        sc = json.loads(a.scores)
        rnd = a.round or len(critic.records(s, slot=slot)) + 1
        r = critic.record(s, a.piece, slot, rnd, sc, a.gap or [], a.rethought)
        out(a, r, f"round {rnd} total {r['total']}/10 -> {r['state'].upper()}: {r['why']}")
    elif a.action == "calibrate":
        r = critic.calibrate(s)
        out(a, r, f"critic calibration: {r['agree']}/{r['covered']} agree ({r['status'].upper()}). " + r["why"]
            + "".join(f"\n  MISMATCH {m['piece']}: user said {m['verdict']}, critic gave {m['total']}/10" for m in r["mismatches"]))
        if r["status"] != "calibrated": sys.exit(1)
    else:
        rs = critic.records(s, slot=a.slot, piece=a.piece)
        out(a, {"rounds": rs, "recurring_gaps": critic.recurring_gaps(s)},
            "\n".join(f"[{r['slot']} r{r['round']}] {r['piece']} {r['total']}/10 gaps: {'; '.join(r['gaps'])}" for r in rs) or "(no critic rounds yet)")

def _gaps(s):
    """Fold gaps.jsonl into {id: record}. Open until a close op names how it was fixed."""
    path = s.root / "gaps.jsonl"; g = {}
    for r in read(path):
        if r.get("op") == "gap": g[r["id"]] = {**r, "open": True}
        elif r.get("op") == "close" and r.get("id") in g: g[r["id"]].update(open=False, how=r.get("how"), by=r.get("by"))
    return g

def cmd_step(a):
    """Log the steps behind a piece (brief, mockup, layout, fixes), so an approved piece teaches the process, not only the end image."""
    s = store(a)
    if a.action == "add":
        if not (a.piece and a.text): die("step add needs --piece and --text")
        if a.piece not in s.generations(): die(f"unknown piece {a.piece}; log it first", 1)
        n = len([x for x in read(s.steps_p) if x.get("piece") == a.piece]) + 1
        r = append(s.steps_p, {"op": "step", "piece": a.piece, "n": n, "text": a.text, "file": a.file})
        out(a, r, f"step {n} logged for {a.piece}")
    else:
        rs = [x for x in read(s.steps_p) if not a.piece or x.get("piece") == a.piece]
        out(a, {"steps": rs}, "\n".join(f"{r['piece']} #{r['n']}: {r['text']}" for r in rs) or "(no steps yet)")

def cmd_slop(a):
    """Cheap slop check of a built page: DOM depth and repeated patterns. A signal, not a verdict."""
    if a.file: html = Path(a.file).read_text(encoding="utf-8", errors="replace")
    elif a.url:
        import urllib.request
        html = urllib.request.urlopen(urllib.request.Request(a.url, headers={"User-Agent": "tastelikeme"}), timeout=20).read().decode("utf-8", "replace")
    else: die("slop needs --file or --url")
    r = slopmod.analyze(html)
    out(a, r, f"elements {r['elements']}, depth max {r['max_depth']} mean {r['mean_depth']}, class sets {r['distinct_class_sets']}\n" + "\n".join("- " + f for f in r["flags"]) + f"\n{r['verdict']}")

def cmd_gap(a):
    """Shortfall ledger. Any difference you notice between the piece and the reference is a gap, and open gaps block `deliver`.
    Naming the region and the medium records one pass, which is what forces a medium switch after two."""
    s = store(a); path = s.root / "gaps.jsonl"; gs = _gaps(s)
    if a.action == "add":
        if not (a.piece and a.text): die("gap add needs --piece and --text")
        if a.piece not in s.generations(): die(f"unknown piece {a.piece}; log it first", 1)
        if a.region and not a.medium:
            die("gap add with --region needs --medium (code, photocraft, ai-image): a region's pass counts against the medium that made it")
        gid = f"g{len(gs) + 1}"
        rec = {"op": "gap", "id": gid, "piece": a.piece, "text": a.text}
        rot = None
        if a.region:
            reg, med = rotation.region(a.region), rotation.medium(a.medium)
            ok, why, before = rotation.check(s, reg, med)
            if not ok: die(why, 1)
            rec.update(region=reg, medium=med)
            append(path, rec)
            rot = {**rotation.state(rotation.passes(read(path)).get(reg, [])), "region": reg}
            if before["medium"] and before["medium"] != med:
                step = (f"medium switch: region '{reg}' moved from {before['medium']} to {med}"
                        + (f" after {before['run']} passes on {before['medium']}" if before["run"] >= rotation.MAX_PASSES else ""))
                n = len([x for x in read(s.steps_p) if x.get("piece") == a.piece]) + 1
                append(s.steps_p, {"op": "step", "piece": a.piece, "n": n, "text": step, "file": None})
                rot.update(switched_from=before["medium"], step=step)
        else:
            append(path, rec)
        out(a, {"gap": gid, "piece": a.piece, "open": True, "rotation": rot},
            f"gap {gid} logged for {a.piece}. It blocks delivery until fixed in a new piece and closed."
            + (f"\nregion '{rot['region']}': {rot['run']} pass(es) on {rot['medium']}"
               + (f", untried there: {', '.join(rot['untried'])}" if rot["untried"] else ", every medium tried")
               + (f"\nstep logged: {rot['step']}" if rot.get("step") else "")
               if rot else
               "\nName the region and medium next time (--region \"headline words\" --medium code) so a second pass on one medium forces a switch."))
    elif a.action == "none":
        if not (a.piece and a.text): die("gap none needs --piece and --text: what you compared at full size and found equal")
        if a.piece not in s.generations(): die(f"unknown piece {a.piece}; log it first", 1)
        if any(g["open"] for g in gs.values() if g["piece"] == a.piece): die("this piece still has open gaps", 1)
        append(path, {"op": "compared", "piece": a.piece, "text": a.text})
        out(a, {"piece": a.piece, "compared": True}, f"comparison recorded for {a.piece}: no remaining gap")
    elif a.action == "close":
        if not (a.id and a.how): die("gap close needs --id and --how (what changed) ")
        if a.id not in gs: die(f"unknown gap {a.id}", 1)
        if not a.by: die("gap close needs --by <newer piece id> that fixes it; fix and log a new piece first", 1)
        if a.by not in s.generations(): die(f"unknown piece {a.by}", 1)
        append(path, {"op": "close", "id": a.id, "how": a.how, "by": a.by})
        out(a, {"gap": a.id, "open": False}, f"gap {a.id} closed by {a.by}")
    else:
        rows = [g for g in gs.values() if (not a.piece or g["piece"] == a.piece)]
        rots = rotation.regions(s)
        out(a, {"gaps": rows, "open": sum(g["open"] for g in rows), "rotations": rots},
            "\n".join(f"[{'open' if g['open'] else 'closed'}] {g['id']} {g['piece']}"
                       + (f" ({g['region']} on {g['medium']})" if g.get("region") else "")
                       + f": {g['text']}" for g in rows)
            + "".join(f"\n{'STALLED, switch medium' if st['stalled'] else 'ok'} {reg}: "
                       + ", ".join(f"{m} x{n}" for m, n in st["counts"].items())
                       + (f" | untried: {', '.join(st['untried'])}" if st["untried"] else " | every medium tried")
                       for reg, st in rots.items()) or "(no gaps)")

def cmd_deliver(a):
    """Delivery gate. Refuses to mark a piece deliverable while any known shortfall is open or no comparison was logged."""
    s = store(a); gens = s.generations()
    if a.piece not in gens: die(f"unknown piece {a.piece}; log it first", 1)
    gs = [g for g in _gaps(s).values() if g["piece"] == a.piece]
    openg = [g for g in gs if g["open"]]
    crit = critic.records(s, piece=a.piece)
    problems = []
    compared = any(r.get("op") == "compared" and r.get("piece") == a.piece for r in read(s.root / "gaps.jsonl"))
    if not gs and not crit and not compared:
        problems.append("no side-by-side comparison logged. Compare the piece with the reference, then run `gap add` for EVERY difference (or `critic record` a pass, or `gap none --text <what I compared>` once truly equal). An empty list must be earned by a logged comparison.")
    if openg:
        problems.append(f"{len(openg)} open gap(s): " + "; ".join(g["text"] for g in openg) + ". Fix them in a new piece, log it, close each gap with --by, then deliver the NEW piece.")
    if crit and crit[-1]["total"] < critic.PASS_AT and not a.with_open_gaps:
        problems.append(f"critic scored {crit[-1]['total']}/10, below {critic.PASS_AT}. Iterate.")
    # Medium rotation: a region stuck on one medium for two passes cannot go on with that medium,
    # and its gap cannot be waived while a medium is still untried for it.
    rots = rotation.regions(s); hard = []
    for g in gs:
        st = rots.get(g.get("region") or "")
        if not st or not st["stalled"] or not st["untried"]:
            continue
        hard.append(f"gap {g['id']} sits in region '{g['region']}', which has failed {st['run']} passes on {st['medium']}. "
                    f"That medium is not working there: switch to a medium not yet tried for it "
                    f"({', '.join(st['untried'])}) and log that pass with `gap add --region \"{g['region']}\" --medium <new medium>`; "
                    f"the switch is written into the step log. Do not tweak the same medium a third time, "
                    f"and do not declare the gap unfixable before another medium has tried it.")
    if hard:
        out(a, {"deliverable": False, "problems": hard + problems, "rotations": rots},
            "NOT DELIVERABLE. Do not send this to the user.\n- " + "\n- ".join(hard)
            + "\nThe medium switch is a step, not a suggestion: a gap that survives two passes on one medium changes medium."); sys.exit(1)
    if problems and not (a.with_open_gaps and a.reason):
        out(a, {"deliverable": False, "problems": problems},
            "NOT DELIVERABLE. Do not send this to the user.\n- " + "\n- ".join(problems)
            + "\nA known shortfall means iterate first. Only if you truly cannot fix it: --with-open-gaps --reason \"<why>\" and state the gap to the user."); sys.exit(1)
    append(s.gens_p, {"op": "deliverable", "id": a.piece, "open_gaps": [g["text"] for g in openg], "reason": a.reason})
    out(a, {"deliverable": True, "open_gaps": [g["text"] for g in openg]}, f"{a.piece} is deliverable" + (" WITH disclosed open gaps: " + "; ".join(g["text"] for g in openg) if openg else ""))

def cmd_spec(a):
    """Spec interview: turn a rough idea into a detailed, checkable spec before building. Files under <store>/specs/."""
    s = store(a, need=False); d = s.root / "specs"
    if a.action == "questions":
        qs = [{"slot": k, "ask": q, "needs_number": m} for k, q, m in specmod.slots(a.kind)]
        out(a, {"kind": a.kind, "questions": qs}, "\n".join(f"{i}. [{x['slot']}] {x['ask']}" for i, x in enumerate(qs, 1)))
        return
    if a.action == "new":
        if not a.title: die("spec new needs --title")
        slug = re.sub(r"[^a-z0-9]+", "-", a.title.lower()).strip("-") or "spec"
        d.mkdir(parents=True, exist_ok=True); path = d / f"{slug}.md"
        if path.exists(): die(f"{path} exists; edit it, or pick another title", 1)
        path.write_text(specmod.template(a.kind, a.title), encoding="utf-8")
        out(a, {"path": str(path), "kind": a.kind}, f"created {path}. Fill every section with the user's answers, then run: tastelikeme spec check --file {path}")
        return
    if a.action == "plan":
        if a.file:
            path = Path(a.file)
            if not path.is_file(): die(f"no such spec file {path}", 1)
            text = path.read_text(encoding="utf-8")
        elif a.text:
            text = a.text
        else:
            die("spec plan needs --file <spec> or --text \"<brief>\"")
        res = feasibility.analyze(text)
        out(a, res, feasibility.render(res)); return
    if not a.file: die(f"spec {a.action} needs --file")
    path = Path(a.file)
    if not path.is_file(): die(f"no such spec file {path}", 1)
    text = path.read_text(encoding="utf-8")
    if a.action == "show":
        out(a, {"path": str(path), "text": text}, text); return
    kind, probs = specmod.check(text)
    if probs:
        out(a, {"ready": False, "kind": kind, "problems": probs},
            "NOT READY. Ask the user, then fix:\n" + "\n".join(f"- [{x['slot']}] {x['problem']}. {x['ask']}" for x in probs)); sys.exit(1)
    med = feasibility.summary(text)
    out(a, {"ready": True, "kind": kind, "medium": med},
        f"spec is ready. Medium plan: {med['overall']}" + (f" (AI generation flagged for: {', '.join(med['flagged_slots'])}). {med['advice']}" if med['flagged_slots'] else "; code-only is practicable.") + " Build from it, then tick every line under ## checks before delivering.")

def cmd_status(a):
    s = store(a); items = s.canon().values()
    root, source = resolve(a.home)
    canon = discover_canon()
    d = {"root": str(s.root), "store_source": source, "canon_store": str(canon) if canon else None,
         "is_canon": bool(canon and canon == s.root),
         "canon": len(items), "undescribed": sum(1 for i in items if not i.get("description")),
         "generations": len(s.generations()), "verdicts": len(s.verdicts()), "embedder": active_backend(s),
         "config": s.config(), "due": gens_due(s)}
    if canon and canon != s.root:
        d["warning"] = f"this store is not the canon; the canon is at {canon}. Verdicts written here will not reach it."
    out(a, d)

def build():
    p = argparse.ArgumentParser(prog="tastelikeme", description="Taste canon CLI: primitives for your own agent. No API keys, no model calls.")
    p.add_argument("--home", help="store dir (default: a canon checkout if one is found, else $TASTELIKEME_HOME, else ./.tastelikeme)")
    p.add_argument("--json", action="store_true", help="machine-readable output (agents)")
    p.add_argument("--non-interactive", action="store_true", help="never prompt")
    p.add_argument("--version", action="version", version=__version__)
    sp = p.add_subparsers(dest="cmd", required=True)
    def add(name, fn, help):
        q = sp.add_parser(name, help=help); q.set_defaults(fn=fn); return q
    q = add("init", cmd_init, "create the store"); q.add_argument("--cadence"); q.add_argument("--distill-every", type=positive_int)
    q.add_argument("--allow-new-store", action="store_true", help="start a store even when a canon store already exists on this machine")
    q = add("config", cmd_config, "show or set config"); q.add_argument("--set", metavar="KEY=VALUE")
    q = add("ingest", cmd_ingest, "add saved content"); q.add_argument("source", choices=list(sources.SOURCES)); q.add_argument("target")
    q.add_argument("--no-prompt", action="store_true"); q.add_argument("--batch", type=positive_int, default=25)
    q = add("prompt", cmd_prompt, "emit the creative-director description prompt for undescribed items"); q.add_argument("--batch", type=positive_int, default=25)
    q = add("describe", cmd_describe, "save an item description"); q.add_argument("--id"); q.add_argument("--text"); q.add_argument("--stdin", action="store_true")
    q = add("canon", cmd_canon, "list canon and emergent clusters"); q.add_argument("--k", type=positive_int); q.add_argument("-v", "--verbose", action="store_true")
    q = add("label", cmd_label, "name a cluster (human display only)"); q.add_argument("cluster"); q.add_argument("name")
    add("due", cmd_due, "is a generation due per cadence?")
    for nm, fn, h in (("brief", cmd_brief, "rubric + top liked/disliked exemplars for the request's cluster"),
                      ("next", cmd_next, "brief + generation instructions + due state")):
        q = add(nm, fn, h); q.add_argument("--no-images", action="store_true", help="skip resolving image files for exemplars"); q.add_argument("--request"); q.add_argument("--cluster"); q.add_argument("--n", type=positive_int, default=3)
        if nm == "next": q.add_argument("--purpose", help="thumbnail, script, tweet... a tag, not a taste category")
    q = add("assets", cmd_assets, "copy/download every canon image into the store so generators can view them"); q.add_argument("--local-only", action="store_true")
    q = add("log", cmd_log, "record a generated piece"); q.add_argument("--request"); q.add_argument("--purpose"); payload = q.add_mutually_exclusive_group(); payload.add_argument("--text"); payload.add_argument("--file"); q.add_argument("--id")
    q = add("verdict", cmd_verdict, "thumbs up/down (+ targeted feedback)"); q.add_argument("--piece"); vote = q.add_mutually_exclusive_group(); vote.add_argument("--up", action="store_true")
    vote.add_argument("--down", action="store_true"); q.add_argument("--feedback"); q.add_argument("--aspect")
    q.add_argument("--strength", type=int, choices=range(1, 6), help="how strong the verdict is, 1 mild to 5 huge like / horrible, from the user's own words"); q.add_argument("--quote", help="the user's exact words")
    q = add("step", cmd_step, "log the steps behind a piece (brief, mockup, layout, fixes): add | list"); q.add_argument("action", choices=["add", "list"]); q.add_argument("--piece"); q.add_argument("--text"); q.add_argument("--file")
    q = add("slop", cmd_slop, "cheap slop check of a built page: DOM depth, repeated class sets, repeated icons"); q.add_argument("--file"); q.add_argument("--url")
    q = add("distill", cmd_distill, "emit the rubric-distillation prompt"); q.add_argument("--all", action="store_true"); q.add_argument("--cluster")
    q = add("rubric", cmd_rubric, "show or set the rubric"); q.add_argument("action", choices=["show", "set"]); q.add_argument("--text"); q.add_argument("--cluster")
    q = add("critic", cmd_critic, "independent critic loop vs a bar image: prompt | record | show | calibrate (critic must pass what the user liked and fail what they disliked)"); q.add_argument("action", choices=["prompt", "record", "show", "calibrate"])
    q.add_argument("--piece"); q.add_argument("--target", help="canon id or image path of the bar image (never an AI-generated target)"); q.add_argument("--slot", help="brief family, e.g. Z, so rounds and prior verdicts chain")
    q.add_argument("--scores", help='JSON, keys: composition, palette_material, type, object, story'); q.add_argument("--gap", action="append"); q.add_argument("--round", type=positive_int); q.add_argument("--rethought", action="store_true")
    q = add("gap", cmd_gap, "ledger of known shortfalls vs the reference: add | close | list. Open gaps block deliver; --region + --medium count a pass and force a medium switch after two"); q.add_argument("action", choices=["add", "close", "list", "none"]); q.add_argument("--region", help="the part of the piece the gap sits in (headline words, the hands)"); q.add_argument("--medium", help="the medium that made this pass: code, photocraft, ai-image (or your own name)")
    q.add_argument("--piece"); q.add_argument("--text"); q.add_argument("--id"); q.add_argument("--how"); q.add_argument("--by")
    q = add("deliver", cmd_deliver, "gate: refuses while a known gap is open or no comparison was logged"); q.add_argument("--piece", required=True)
    q.add_argument("--with-open-gaps", action="store_true"); q.add_argument("--reason")
    q = add("spec", cmd_spec, "spec interview for any piece: questions | new | check | show | plan. Build only from a spec that passes check; plan picks code vs AI generation per element before building"); q.add_argument("action", choices=["questions", "new", "check", "show", "plan"])
    q.add_argument("--kind", choices=list(specmod.KINDS), default="generic"); q.add_argument("--title"); q.add_argument("--file"); q.add_argument("--text")
    add("status", cmd_status, "counts and config")
    return p

def main(argv=None):
    a = build().parse_args(argv)
    try: a.fn(a)
    except BrokenPipeError: pass
    except KeyboardInterrupt: sys.exit(130)
    except (ValueError, TypeError, OSError, argparse.ArgumentTypeError) as exc:
        die(str(exc))

if __name__ == "__main__":
    main()
