---
name: tastelikeme
description: Generate content in a person's own taste and learn from their feedback, using the tastelikeme CLI. Use when the user wants work that matches the things they save (Pinterest, are.na, X bookmarks, a local folder), asks you to generate and judge pieces against their taste, or asks you to run or continue a taste loop.
---

# tastelikeme

You turn the user's saved references into a taste loop. The CLI stores and retrieves. You are the intelligence: you look at the images, write the descriptions, generate the pieces and judge them.

Run it as: `tastelikeme --json --non-interactive <command>`
If it is not installed: `uvx --from git+https://github.com/Unselfisheologism/tastelikeme tastelikeme --json --non-interactive <command>`

## Where the store lives (read this first)

The store is the ledger: canon, verdicts, gaps, steps, generations. A store created in a scratch directory is not the canon, and a verdict written there never reaches the rubric or the critic.

1. **Open the existing store; do not start a new one for real work.** When the work belongs to a canon that already exists (a private repo, a shared directory), check it out and point every command at it: `git clone <canon repo> ~/tastelikeme-canon`, then `tastelikeme --home ~/tastelikeme-canon/store ...`. The CLI also finds a canon by itself at `$TASTELIKEME_CANON`, `~/tastelikeme-canon`, `~/work/tastelikeme-canon` or `~/canon`.
2. `init` refuses to start a second store while a canon exists on the machine. `--allow-new-store` is the only way past that check, and it is for a genuinely new canon, not for a scratch copy.
3. `status` reports `root`, `store_source` and `is_canon`. If `is_canon` is false while `canon_store` is set, stop and fix the path before writing anything.
4. A store under `/tmp` is scratch. Fine for trying the CLI, never for a round whose verdicts belong to the user's canon.

## Principles (the author's design, 2026-11-17)

1. **CLI, not MCP.** Every agent can run shell commands. Humans get interactive prompts. You use flags and `--json`.
2. **Ask for a source first.** Before anything else, the user picks where their taste lives: are.na, Pinterest, X bookmarks, a local folder, a Figma file. Do not guess a source.
3. **Vision is mandatory for images.** If the references are images, open and look at them. If you cannot see images, say so and mark your descriptions `[text-only]`. Never describe an image you did not look at.
4. **Match modality.** What you generate is the same kind of thing as the references. Image references mean image output. Text references mean text output. If the user asks for a different modality than their references, tell them the taste data does not cover it.
5. **Loop, proactively.** Generate continuously, without waiting to be asked, on the cadence the user set. The user owns the cadence, whether you or they drive the CLI. Keep going until the user says stop.
6. **Every piece gets a verdict.** Thumbs up or down, plus an optional note on what was liked or disliked. Log it locally beside the piece.
7. **Feedback is specific, not social.** Ask which part worked or missed. Compliments and venting carry no signal, so ask the user to skip them. If a verdict is vague, ask once for the part.
8. **Branch, never predefine.** People like different things for different purposes. The CLI clusters saved items and verdicts into themes by embedding. Never impose categories like "retro" or "stickman". A name is optional, for humans only, and you write it from the references.
9. **Files are the truth.** Your context will be compacted. Re-read the brief before every generation. Never rely on remembered taste.
10. **No API keys.** Never ask the user for one.

## Setup

1. `init` once, for a new canon only (see Where the store lives). Set the cadence with `config --set cadence=<3d|weekly|off>`.
2. `ingest <pinterest-export|folder|arena|x-export|pinterest> <target>`. For Pinterest use `pinterest-export` with the data export zip (Settings, Privacy and data, Request your data).
3. `prompt` returns undescribed items and a creative-director prompt. Look at each item and describe subject, palette, composition, mood and why it works. Save with `describe --stdin` (JSON lines `{"id","description"}`).
4. `canon` shows the emergent clusters. Optionally `label <cluster> "<name>"`.

## Each generation

1. `due` says whether one is due. Run when it is due or when the user asks.
2. `next --request "<what to make>" --purpose <thumbnail|script|tweet|...>`. Open every image under LOOK AT THESE IMAGES FIRST. Follow the rubric and the liked and disliked exemplars.
2b. Before making anything, run `spec plan --file <spec>` (or `--text "<brief>"` for a plain request or a reference you described). It says per element whether code can draw it or AI image/video generation is needed (oil painting, realistic faces, fabric folds, photographs). If it flags AI generation, tell the user the split and apply their rules on AI generation before building. Never flatten a painterly element into a placeholder shape.
3. Make the piece. Do not copy a reference. Take its principles and compose something original.
4. `log --request "..." --purpose ... --text "..."` or `--file <path>`. Keep the piece id. A verdict on a piece that was never logged is never refused: `verdict` writes a stub generation, warns, and returns `generation_stub: true`. Fill the stub in with `log --id <piece> --request "..." --file <path>`.
5. DELIVERY GATE (required, not optional): before showing the user any piece, compare it with the reference or bar at full size and run `gap add --piece P --region "<the region>" --medium <code|photocraft|ai-image> --text "..."` for every difference you can see. Fix them in a new piece, `gap close --id G --by NEW --how "..."`, compare again, and repeat. When truly equal run `gap none --piece NEW --text "what I compared"`. Then `deliver --piece NEW`; if it says NOT DELIVERABLE, iterate and do not send. If you can name what a piece lacks, you already know to iterate; sending it anyway is the failure. Only if a gap cannot be fixed with the method: `deliver --with-open-gaps --reason "..."` and state the gap to the user. **Medium rotation is enforced:** a gap that survives two passes on the same medium means that medium is not working for that region. The next pass must use a medium not yet tried there. The CLI refuses a third pass on one medium, refuses `--with-open-gaps` while a medium is still untried for the region, and logs the switch as a step so the next pass starts on the new medium.
6. Optional critic gate: `critic prompt --piece P --target <canon id|image> --slot S`, hand it to an independent agent, then `critic record ...`. Pass is 8/10 or more.
7. Show the user the piece (only once `deliver` passed) and ask for up or down. `verdict --piece <id> --up|--down`.
8. If the result has `needs_followup`, ask that exact question. Then `verdict --piece <id> --feedback "<their answer>" --aspect <palette|layout|pacing|subject|tone>`.
9. If `distill_due` is true: run `distill`, write the rubric, save it with `rubric set --text "..."`.

## When the user says stop

Run `distill --all`, save the rubric with `rubric set`, and tell the user that the rubric plus the liked and disliked exemplars is their reusable taste eval. The logs are the raw data. The rubric is the distilled eval.

## Do not

- Do not invent categories. Clusters are computed.
- Do not skip the verdict step, and never log a verdict the user did not give.
- Do not run two writers on one store.
- Do not send the user's canon, verdicts or store anywhere public.

## Remake a video from a link

When the user asks you to remake a video and provides a link:

1. Use `yt-dlp` and `ffmpeg` to inspect source frames only. Make a contact sheet and inspect at least one full frame. Do not reuse the downloaded video as the remake.
2. Rebuild every scene by hand in Pillow, using numpy when useful. Use shared helpers for text, paper texture and vignette. Draw at 2x the target resolution (2x supersampling), then render the finished scene images as PNG frames.
3. For pixel icons, draw them at 32px and scale with nearest-neighbor resampling. For an orbit or ring of icons, vary their scale with depth. When a figure is needed, build a silhouette mask and apply a vertical gradient fill.
4. Keep scene order and match the source duration, frame rate and aspect ratio. Encode the rendered frames with ffmpeg using libx264.
5. Match the source's visual treatment as well as its scene sequence. Flat silhouettes are a poor substitute when the reference uses soft, glowing figures. Add glow and atmospheric detail where the source has them; do not treat a scene match as sufficient.
6. State simplifications plainly. If a panel stands in for real footage, say plainly that it is drawn, not photographed. Disclose meaningful cuts, omitted audio, or other differences from the source.

## Learnings from Taste Labs (added 2026-12-05, v0.6.0)
Source: the tastelabs.com research (their paper arXiv 2612.04369, DesignPref, the Amplify posts). Four habits:

1. **Verdict strength and date.** Log every verdict with `--strength 1-5` (1 mild, 3 clear, 5 very strong) from how strongly the user reacted. Record the like or dislike and the strength only; do not store the user's words verbatim (`--quote` is optional and off by default). The date is stamped automatically. A strong like outranks a mild "fine". `brief` and `distill` list stronger verdicts first and show strength and date. Never invent a strength the user's reaction does not support. Why: DesignPref found designers disagree a lot, and one person's own graded verdicts beat a pooled model on 20x more data.
2. **Calibrate the critic.** Run the critic on pieces the user liked and on pieces they disliked, then `tastelikeme critic calibrate`. It must pass (8/10 or more) every liked piece and fail every disliked one. It exits 1 and lists mismatches otherwise. Until it says `calibrated`, treat the critic's pass as a hint, not a gate.
3. **Log the steps of approved work.** For each piece, `tastelikeme step add --piece P --text "<what was done and why>"` as you go (brief, reference study, mockup, layout, fixes). Steps of liked pieces appear under the liked exemplars in `brief`. The process is the training signal, not only the final image.
4. **Slop check for sites.** `tastelikeme slop --file page.html` (or `--url`) reports DOM depth, repeated class sets, repeated icons and text volume. In the paper real sites average depth 10.65 against 5.65 for LLM pages, and models reuse the same icon sets and write about 5.9x less content. Treat flags as a reason to look closer and vary the structure, not as a verdict.

## Craft lessons from poster and cover remakes (general)
Distilled from several code-drawn and hybrid remakes of posters and album covers. These are technique notes only. Personal verdicts, ratings and quotes stay in the user's private canon store, never here.

### Close known gaps before the user sees it
1. Hold a draft back with a listed gap set (fonts, wordmark letters, small details, orbit shape, sparkles). Log gaps with `gap add`, close with `gap close --by`, then `critic record` and `deliver`. The fixed version beats the first draft.
2. Overlay-diff nudging: render, diff against the reference, nudge shapes by eye, repeat. Compare and nudge; never extract outlines or use the reference as a stencil.
3. Find the real fonts by testing free candidates against the reference text bounding boxes. Fit, do not guess, curves: fit ellipse parameters (centre, axes, tilt) to a reference curve.
4. For a jagged pixel look use a coarse pixel grid snap on hand-placed polygons, not random edge jitter.
5. Critic scores are 0-3 composition, 0-3 palette_material, 0-2 type, 0-1 object, 0-1 story. Say when a score is a self-score and not a fresh judge.
6. Disclose measured items (grid positions, wordmark extents, curve fits) alongside what is pure code.

### Dithered and glitch imagery (clouds, haze, texture)
1. Name a visual feature the way the user names it, then study zoomed crops of exactly that region in the reference before building it.
2. Clouds in dithered imagery are hard-thresholded masses, not soft haze: near two-tone against saturated colour, salt-and-pepper edges, short diagonal slashes, thin streaks near the limb. Build them as a threshold of layered noise (large patches + stretched streak noise + 1px and 0.5px grit), not as blended alpha.
3. Smooth domain-warped swirls read as marbling. Fine, fragmented, speckled streaks read as the real thing.
4. A colour haze is an overlay whose strength rises across the disc toward one limb. Put stripe and stipple textures on top so they show through.
5. Texture goes on last: stripe interlace and stipple dither after haze and clouds.
6. Rotated noise leaves wedge artifacts. Make the tile 1.5x larger and crop the centre.
7. Measure text extents (x range, y range), not shapes. Fit the font by stretching a similar typeface to those boxes, and disclose the font is a stand-in. Re-measure after adding a stroke, since stroke inflates cap height.

### Hybrid rule: photo elements need photo or AI plates
1. Code-drawn rendering is for flat graphics (type, arcs, icons) and for images where nothing real-life is present. Real-life elements (trees, grass, people, fruit, sky, scenery) should be photocraft and/or AI-generated.
2. Split the build per element: generate an AI photo plate of the real-life scene first, then draw the flat graphics on top in code at measured positions. A light grain over the composite ties the layers together.
3. Prompt the plate for composition and no text. Name the anchors the layout needs (for example a trunk at horizontal centre) so the code overlays stay legible.
4. Measured overlays can collide with generated content. Nudge overlay positions so text sits on sky or flat areas; the measured value is a starting point.
5. Verify every text zone in zoomed crops against the reference before sending. Side-by-side full views miss overlaps and lost words.
6. Match the reference's quirks, such as a line set upside down, with a tight crop of that zone.
7. Disclose with every delivery which parts are AI-generated and which are code-drawn, and that layout positions were measured, never traced.
8. **Medium rotation is a rule, not a preference.** A gap that survives two passes on the same medium forces a switch to a medium not yet tried for that region: code-to-image, PhotoCraft, or AI image gen. Log every pass with its region and medium (`gap add --region "headline words" --medium code`). The CLI counts passes per region, refuses a third pass on the same medium, refuses `--with-open-gaps` while a medium is still untried there, and writes the switch into the step log so the next pass starts on the new medium. Do not re-tweak the same code-drawn element a third time. PhotoCraft is one valid medium among these, never a default for any kind of element.

### Measure tone before geometry (shaded and photographic elements)
1. When the user says an element is the wrong size or position, fit its silhouette before touching the size: an ellipse fit to its edge where it borders two different neighbours, cross-checked against the layout rules it sits between. On a sphere called "smaller, sitting left, diagonal terminator", the fitted silhouette already matched within 2 px; the real failure was tone, and resizing would have made it wrong in a new way.
2. An object that merges with the background reads as smaller and offset, not as missing. Raise its dark side to the reference's own dark tone (measured, never guessed) and give it the thin rim the reference has; the same geometry then reads at the right size and position.
3. Fit tone across an edge, not with one patch mean: align rows on each row's 50% crossing, take the median value against the offset from that crossing, then fit a curve to it (two exponentials on the lit side, one exponential tail on the dark side). A single mean cannot reproduce a terminator's shape, and a Lambert-style hotspot reads as an airbrushed crescent next to a print.
4. "Remove the bright square" usually means "match that element's tone". If the reference has the element at a measured mean with grain and yours sits near white and flat, matching mean and grain removes the read. Deleting the element diverges from the reference.
5. Compare texture at several scales, not one standard deviation: the spread of a patch minus a blur at 1.2, 2.5, 5 and 10 px separates fine grain from coarse blotches so each can be tuned. A compressed reference JPEG inflates its fine-scale energy; do not chase that part.
6. A code-drawn plate can take the PhotoCraft noise pass and be laid back under its own coverage mask. The grain then matches the paper's, and the pass counts as the medium rotation for that region instead of a third pass in code.
7. Guard every regional pass with a coverage mask and a pixel diff that must show zero changed pixels outside it, and state that in the ledger.

### Measure the reference itself, per column
1. When the user supplies a reference image, the reference is the spec. Percentage positions from a written brief are a starting point at best; on a 736x1041 poster the brief's percentages put the horizon and the copy off the reference's own ink. Measure the reference at its native size before the first build.
2. Per-column ink profiles (first and last dark pixel in each column at a stated threshold), and the same per row, give position, width and edge shape in one read. Re-run the identical sampling on your render and quote both numbers; that pair is the proof, not a side-by-side.
3. Judge small regions at 6x, not 2x. A 127x84 px element, one line of body copy or a single letter is unreadable at 2x. Crop both images at the same scale with nearest-neighbour resampling and put them side by side.
4. Measurement is the only thing you may take from the reference: silhouette bounding box, per-row width profile, per-column ink profile, tone samples, ink fractions. Measuring is allowed; building from what you measured is not, unless you draw it yourself (see the next section).

### Texture and fine linework go on after the screen
1. A halftone or dither re-quantises whatever you did to the tone underneath it. Grain, low-frequency tone transfer and streaks added before the screen get rounded away; added to the screened output they survive (measured sky grain std 3.50 against the reference's 3.69 after the screen).
2. Draw thin rules, small type and single-pixel strokes after the screen too, or they break into dots.
3. Screen parameters are measurable and belong in the spec: match the dot radius to the reference's dot size at output scale (radius 6 at a 1.86x build gave 3.65 px against the reference's 3.80), and compensate the tone you feed it (+0.016 in the mid water, x0.990 in the sky) so the screened result lands back on the reference's tone.

### Check the variable font's axes when type looks light or wide
1. When a line renders lighter and wider than the reference, check the font's declared axis ranges before swapping the face. An out-of-range request (for example Weight or Width outside the font's declared 100-900 and 62-125) is silently clamped to the nearest valid instance, usually the lightest and widest.
2. Set a valid pair (a heavy weight with a slightly condensed width matched the reference's body copy) and add a small stroke (1 px at build scale) to reach the reference's stroke weight. Disclose the face as a stand-in.

### Reproduce from measurements, never from the reference's pixels
1. The reference is for study. Masks, thresholded silhouettes, contour extraction, stencilling and pixel-derived bands taken from it are not allowed, disclosed or not. This is the author's standing rule (2026-11-26: "not an outline sheet or stencil for you"), reaffirmed 2026-12-11 when a piece that used them was accepted: that method is an exception on record, not a precedent.
2. What compliance looks like: measure, then draw. Take the silhouette's bounding box and per-row width profile, tone ramps on a labelled grid, edge and crest raggedness statistics, screen pitch and dot radius, and ink fractions per zone. Reproduce the element from those numbers with generated or drawn geometry (code, PhotoCraft, an AI plate), then re-run the same sampling on your render and quote both sets.
3. Never sample the reference's pixels into the render: no plates clipped to its silhouette, no blended bands taken from its image, no lifted letter masks. If the measurements will not reproduce an element, rotate medium; do not reach for the reference's pixels.
