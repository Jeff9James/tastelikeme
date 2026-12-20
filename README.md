# tastelikeme

Turn the things you save into a **taste canon** your own coding agent can generate against and judge with.

- **CLI, not MCP.** Interactive prompts when a human runs it, strict flags and `--json` when an agent runs it.
- **No API keys.** The repo ships deterministic code only: storage, local CPU embeddings, clustering, retrieval, prompts. Your agent (Claude Code, OpenCode, Codex...) is the intelligence.
- **Loop-agnostic.** The CLI exposes primitives. Your harness, a cron job or you owns the loop.
- **Files are the truth.** `canon.jsonl`, `verdicts.jsonl` and `generations.jsonl` are append-only. The agent session is only a cache, so context compaction cannot lose your taste.

## Install and run (free, CPU only)

```bash
uvx --from git+https://github.com/Unselfisheologism/tastelikeme tastelikeme --help
# or: pipx install git+https://github.com/Unselfisheologism/tastelikeme
```

First embedding run downloads a ~130MB ONNX model (`bge-small-en-v1.5`). No GPU. If it can't download, a hashing embedder takes over with lower quality. The store pins this fallback to avoid mixing incompatible vectors; delete `embedding.json` and `vectors.jsonl` inside the store to retry the local model. `status` reports the active backend.

## Quickstart (human)

```bash
tastelikeme init                              # prompts for cadence
tastelikeme ingest arena my-channel-slug      # or: folder ~/Pictures/inspo
tastelikeme prompt                            # copy this prompt into your agent so it describes each item
tastelikeme canon                             # see your emergent taste clusters
tastelikeme next --request "thumbnail about CRT retro" --purpose thumbnail
tastelikeme log --request "..." --purpose thumbnail --file out.png
tastelikeme verdict --piece <id> --down       # asks one question: which part missed?
tastelikeme brief --request "..."             # the rubric + best liked/disliked exemplars
```

The store lives in `./.tastelikeme`, unless a canon checkout is found first: `--home` wins, then `$TASTELIKEME_HOME`, then `$TASTELIKEME_CANON` / `~/tastelikeme-canon` / `~/work/tastelikeme-canon` / `~/canon`, then `./.tastelikeme`. `init` refuses to start a second store while a canon exists on the machine (`--allow-new-store` overrides); `status` reports `store_source` and `is_canon`.

## Sources (pluggable, in `src/tastelikeme/sources.py`)

| Source | Command | Notes |
|---|---|---|
| are.na channel | `ingest arena <slug-or-url>` | public API, no auth. `TASTELIKEME_ARENA_MAX` caps blocks (default 200) |
| local folder | `ingest folder <path>` | images (png/jpg/webp/...) and .txt/.md |
| X data export | `ingest x-export archive.zip` | reads `data/like.js` and `data/bookmark.js` (also under an archive prefix); test coverage uses synthetic archive fixtures, not a private user archive |
| Pinterest data export | `ingest pinterest-export <export.zip>` | **first-class Pinterest route: every pin on every board, secret boards included.** Request in the app or site: Settings -> Privacy and data -> Request your data; Pinterest emails a download link (can take up to 48 hours). Also accepts the extracted Pins `.html` file. Details below |
| Pinterest board | `ingest pinterest <public-board-url>` | best effort, first-page HTML snapshot only, not a full board; may include non-pin images or break when Pinterest changes markup. Use `pinterest-export` for your full boards |

Add a source: write `def mysource(target): yield {"kind": "image|text|link", "ref": ..., "title": ..., "origin": ...}` and register it in `SOURCES`.

### Pinterest: full boards via your data export

1. In the Pinterest app or on pinterest.com: profile -> Settings -> Privacy and data -> Request your data -> Start request.
2. Pinterest emails a download link (their help page says it can take up to 48 hours).
3. `tastelikeme ingest pinterest-export <export.zip>` (or the `.html` file with the Pins section, extracted from the zip).

Each pin becomes an image item: a `736x` i.pinimg.com URL rebuilt from the export's image id, with your title, note, alt text and board name(s) as its text. One pin saved to several boards merges into one item that names all its boards. Pins without a usable image (videos, missing ids) become link items from their source URL. What it does **not** deliver: the export contains data and links, no image files, so URLs only work while the pins and account stay up; pins already deleted at export time are skipped, and a small share of the rest can still turn out dead. The Pinterest API v5 is deliberately not used: it requires a developer app, OAuth approval, and apps registered on or after 2026-09-14 can be denied board/pin reads for personal accounts. The export format is parsed as-is; if Pinterest changes it, intake fails with a clear error instead of guessing.

## How it works

1. **Ingest** appends items to `canon.jsonl` and prints a premade *creative director* prompt: for each item, subject, palette, composition, mood, why it works. Image items need a **vision-capable agent**. A text-only agent can still describe from titles and text (marked `[text-only]`), and text saves need no vision at all.
2. **Embeddings** run locally on CPU over the descriptions.
3. **Branching is clustering.** There are no predefined categories. Clusters emerge from the vectors (`canon`). The agent may name a cluster (`label`) purely for human readability. Names are never used for retrieval. Retrieval of the canon items nearest your request *is* the branching. `--purpose` (thumbnail, script, tweet) is a separate tag you set per generation.
4. **Verdicts.** `verdict --up|--down`. On a dislike the CLI asks one targeted question (`palette, layout, pacing...`). Agents get `needs_followup` in the JSON and ask the user. Vague feedback is stored, specific feedback is the training data.
5. **`brief`** returns the current rubric plus the top liked and disliked exemplars for the request's cluster. The brief contains the current rubric and a small set of nearest exemplars, not the entire canon. Undescribed canon items do not appear as exemplars.
6. **Re-distill** is verdict-triggered: after every ~20 new verdict events (a changed vote counts again; feedback amendments do not count) (`config --set distill_every=N`), `brief` and `verdict` report `distill_due`. `distill` prints a prompt for your agent, which saves the result with `rubric set`. The rubric plus marked exemplars is input for your own agent judge, not an implemented or calibrated scoring engine. Scoped rubrics do not clear the global distill reminder.
7. **Cadence** is a config value (`init --cadence 3d`, `config --set cadence=weekly`, `off` to stop). `due` reports whether a generation is due, for a human or an agent driver alike.

## Spec interview (blank-spec)

`tastelikeme spec` turns a rough idea into a detailed, checkable spec before anything is built. It is for any kind of piece (`--kind poster|image|video|ui|writing|generic`), and it is the missing step for "make this from a text description alone".

```bash
tastelikeme spec questions --kind poster         # the slots to fill
tastelikeme spec new --kind poster --title "Emmaus"   # writes <store>/specs/emmaus.md
tastelikeme spec check --file .tastelikeme/specs/emmaus.md   # exits 1 and lists every gap
```

`check` flags empty slots, `[?` open questions, vague words ("nice", "modern", "clean") and measurable slots (palette, composition, text, figure) with no number, size or hex. Build only from a spec that passes. A passing `check` also prints a medium plan, and `tastelikeme spec plan --file <spec>` (or `--text "<brief>"`) decides per element whether code alone can draw it or AI image/video generation is needed, before anything is built. It is signal matching (oil paint, realistic skin, fabric folds, photographs vs flat shapes, halftone, type), no model calls, so the agent confirms the call. The agent skill is [`skills/blank-spec/SKILL.md`](skills/blank-spec/SKILL.md): it tells the agent how to interview the user in small rounds, propose answers from the taste store, write yes/no checks, and keep dislikes as rules.

Inspired by the [blank-page](https://github.com/StewdioAI/stewdio-skills/tree/main/skills/blank-page) skill from StewdioAI/stewdio-skills (by Blake Shao), which does this for motion graphics. blank-spec generalizes the idea beyond motion and code-to-video.

## Verdict strength, critic calibration, steps, slop check (v0.6.0)

Four habits taken from the Taste Labs research (arXiv 2612.04369, DesignPref):

```bash
tastelikeme verdict --piece P --up --strength 5   # 1 mild .. 5 huge/horrible; date is stamped
tastelikeme step add --piece P --text "mocked the layout, then fixed the type"   # steps of the work, not only the image
tastelikeme critic calibrate     # critic must pass liked pieces (>=8/10) and fail disliked ones; exit 1 on mismatch
tastelikeme slop --file page.html   # DOM depth, repeated class sets, repeated icons, text volume
```

`brief` ranks liked and disliked exemplars by strength first and shows their date and steps. `slop` is a cheap signal, not a verdict: the paper reports real sites at mean DOM depth 10.65 against 5.65 for LLM pages.

## Agent skill

A ready-made skill for your coding agent lives at [`skills/tastelikeme/SKILL.md`](skills/tastelikeme/SKILL.md). It is also published in [Unselfisheologism/skills](https://github.com/Unselfisheologism/skills/tree/main/tastelikeme).

## Agent instructions (copy-paste into your agent's instructions)

```
You use the `tastelikeme` CLI to generate and judge content in the user's taste.
Always call it with: tastelikeme --json --non-interactive <command>   (uvx --from git+https://github.com/Unselfisheologism/tastelikeme tastelikeme ... if not installed)
Never rely on remembered taste. Files are the truth; your context may be compacted.

Setup / intake:
1. `init` once. `ingest <pinterest-export|folder|arena|x-export|pinterest> <target>`. Pinterest users: `ingest pinterest-export <export.zip>` gives full boards; request the export in the Pinterest app first (Settings -> Privacy and data -> Request your data).
2. `prompt` returns undescribed items plus a creative-director prompt. Describe each item (you must LOOK at image items; if you cannot see images, say so and mark descriptions "[text-only]"). Save with `describe --stdin` (JSON lines {"id","description"}).
3. `canon` shows emergent clusters. Optionally `label <cluster> "<human name>"` for readability only.

Each generation (if `due` says due, or the user asks):
1. `next --request "<what to make>" --purpose <thumbnail|script|tweet|...>`: read the brief (rubric, nearest canon, liked/disliked pieces) and follow it.
2. Make the piece. Record it: `log --request "..." --purpose ... --text "..."` or `--file path`. Keep the returned piece id.
3. Show the user the piece and ask for a thumbs up or down. Record: `verdict --piece <id> --up|--down`.
4. If the result has `needs_followup`, ask the user that exact question, then `verdict --piece <id> --feedback "<their answer>" --aspect <palette|layout|pacing|subject|tone>`.
5. If `distill_due` is true: run `distill`, write the rubric it asks for, save with `rubric set --text "..."`.

Generation frequency is the user's config (`due`, `config --set cadence=...`). Keep producing on cadence until the user says stop. On stop, run `distill --all`, save the rubric, and tell the user the rubric and liked/disliked exemplars are their reusable eval.
Never ask the user for API keys. Never invent categories; clusters are computed.
```

## Input and storage limits

- Global flags `--home`, `--json`, and `--non-interactive` go **before** the command. `--json` never prompts and returns one JSON document on successful data commands; errors use stderr and nonzero exit codes. `ingest` includes its description prompt in the JSON `prompt` field.
- Folder intake uses extensions, not image decoding: nested images/text are included, unsupported extensions are ignored, and corrupt files with image extensions are still queued for the vision agent to inspect. Local file paths must remain accessible to your agent. Text intake is capped at 4,000 characters per file.
- Cluster keys come from a representative item, so they can change after new content or descriptions. Display labels follow surviving member anchors, but merges/splits can move a label or hide a conflicting label. Cluster-scoped rubrics use the current key and are not automatically migrated. Retrieval never uses display labels.
- Run one writer per store. Append-only JSONL is not a transactional database. Invalid JSONL raises an error with its path and line number rather than silently dropping your history. Back up the store before repairing it.
- File generations record a path, not a copy. Reusing an explicit piece ID is rejected. Auto-generated IDs are unique, including rapid repeated generations.
- Network intake is best effort. are.na private/missing channels return an error; the default public-channel scan cap is 200 blocks. A network failure after some items were added can leave a partial import with a warning on stderr. Pinterest export intake parses the Pins HTML of the current account-export format; a format change makes it fail with a clear error, not a guess.

## Tests

```bash
pip install -e . && python -m unittest discover -s tests
```
The end-to-end test covers init, folder ingest, description prompt, describe, clustering, log, verdict with follow-up, distill trigger, rubric, brief, cadence and the X and Pinterest exports.

The hardening suite also checks JSON-only agent intake, invalid inputs without partial writes, exact verdict boundaries, repeated IDs, malformed archives, exact are.na caps, display-only labels, model fallback dimensions, and Pinterest export parsing (secret boards, dead pins, board merges, bad archives). Network sources are tested separately from the deterministic suite.

MIT licensed.


## Vision: generators see the real images

`brief` and `next` now resolve an actual image file for every canon exemplar (and for liked/disliked pieces that are image files) and print them under **LOOK AT THESE IMAGES FIRST**; `--json` adds `images` and a per-exemplar `image` path. A vision-capable agent must open those files before generating: descriptions are summaries, the images are the taste. Pass `--no-images` to skip.

- Local files are copied into `.tastelikeme/assets/` at ingest, so the store carries its own images.
- URL items (Pinterest export pins) are downloaded once into `assets/` and cached.
- `tastelikeme assets` backfills an older store; it reports ids whose image is gone (moved file, dead URL). Re-ingest those files.

## Critic loop (independent judge vs a bar image)
`tastelikeme critic prompt --piece P --target <canon id|image> --slot S` builds a fresh-context judge brief (rubric: composition 3, palette/material 3, type 2, object 1, story 1; prior round's score and gaps included for consistency). Hand it and both images to an independent agent, then `critic record --piece P --slot S --scores '{...}' --gap '...'`. It returns pass (>= 8/10), continue (fix ALL gaps, max 3 loops), stall (same gap twice or no +1 in 2 rounds: rethink layout, record with --rethought) or stalled (deliver with open gaps stated). `critic show` lists rounds and recurring gaps; `distill` folds recurring gaps into the rubric prompt. The target is always a real bar image, never AI-generated. Pattern adapted from achimala/dream-loop.

## Delivery gate (known shortfalls force another iteration)

Added after a remake went out with its gaps already known ("weaker than yours"). Knowing a gap and sending anyway is the failure this prevents.

1. After making a piece, compare it side by side with the reference at full size, one object at a time.
2. `tastelikeme gap add --piece P --text "<difference>"` for EVERY difference you see. Each open gap blocks delivery.
3. Fix them in a NEW piece, `log` it, then `gap close --id G --by NEWPIECE --how "<what changed>"`. A gap can only be closed by a newer piece.
4. Compare the new piece again and repeat. When truly equal, `gap none --piece NEW --text "<what I compared>"`.
5. `tastelikeme deliver --piece NEW` exits non-zero ("NOT DELIVERABLE, do not send") while any gap is open or no comparison was logged. Only a deliverable piece goes to the user.
6. If a gap cannot be fixed with the method, `deliver --with-open-gaps --reason "<why>"` is allowed, and the open gaps must be stated to the user with the piece. Not allowed while a medium is still untried for that region (next section).

### Medium rotation (a gap that survives two passes changes medium)

A medium that is not producing a decent result does not get there with a third tweak. Added after a poster remake kept re-working the same code-drawn type across several passes while the words still had no tilt, when the fix was to change medium.

A **pass** is one build of one region on one medium. Name both when you log a gap:

```bash
tastelikeme gap add --piece P --region "headline words" --medium code --text "the words are not tilted"
```

`--medium` takes `code`, `photocraft`, `ai-image`. Aliases (`pillow`, `code-to-image`, `ai`, `ai image gen`, `PhotoCraft`) fold into those three; any other name counts as its own medium. Several gaps in the same region of the same piece are one pass.

- Two passes on one medium with the gap still open stall that region. A third `gap add` for it is refused unless it names a medium **not yet tried** there, and the error lists the untried ones.
- The switch is written into the step log (`medium switch: region 'headline words' moved from code to photocraft after 2 passes on code`), so the next pass starts on the new medium and `brief` carries the process.
- `deliver` reports every stalled region and refuses `--with-open-gaps` while a medium is still untried for it. Trying the remaining medium comes before declaring a gap unfixable.
- `gap list` shows each region's passes per medium and which media are untried.
- Gaps logged without `--region` and `--medium` still block delivery as before, but they do not count as passes.

## Build kits

Self-contained build kits for recurring visual work live beside the CLI, so a piece can be rebuilt without re-deriving its system.

- [`reticle/`](reticle/) — the RETICLE poster series: palette, type roles, all-sky chart generator, dot-matrix texture script, and the 015 template.
