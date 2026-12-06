---
name: tastelikeme
description: Generate content in a person's own taste and learn from their feedback, using the tastelikeme CLI. Use when the user wants work that matches the things they save (Pinterest, are.na, X bookmarks, a local folder), asks you to generate and judge pieces against their taste, or asks you to run or continue a taste loop.
---

# tastelikeme

You turn the user's saved references into a taste loop. The CLI stores and retrieves. You are the intelligence: you look at the images, write the descriptions, generate the pieces and judge them.

Run it as: `tastelikeme --json --non-interactive <command>`
If it is not installed: `uvx --from git+https://github.com/Unselfisheologism/tastelikeme tastelikeme --json --non-interactive <command>`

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

1. `init` once. Set the cadence with `config --set cadence=<3d|weekly|off>`.
2. `ingest <pinterest-export|folder|arena|x-export|pinterest> <target>`. For Pinterest use `pinterest-export` with the data export zip (Settings, Privacy and data, Request your data).
3. `prompt` returns undescribed items and a creative-director prompt. Look at each item and describe subject, palette, composition, mood and why it works. Save with `describe --stdin` (JSON lines `{"id","description"}`).
4. `canon` shows the emergent clusters. Optionally `label <cluster> "<name>"`.

## Each generation

1. `due` says whether one is due. Run when it is due or when the user asks.
2. `next --request "<what to make>" --purpose <thumbnail|script|tweet|...>`. Open every image under LOOK AT THESE IMAGES FIRST. Follow the rubric and the liked and disliked exemplars.
2b. Before making anything, run `spec plan --file <spec>` (or `--text "<brief>"` for a plain request or a reference you described). It says per element whether code can draw it or AI image/video generation is needed (oil painting, realistic faces, fabric folds, photographs). If it flags AI generation, tell the user the split and apply their rules on AI generation before building. Never flatten a painterly element into a placeholder shape.
3. Make the piece. Do not copy a reference. Take its principles and compose something original.
4. `log --request "..." --purpose ... --text "..."` or `--file <path>`. Keep the piece id.
5. DELIVERY GATE (required, not optional): before showing the user any piece, compare it with the reference or bar at full size and run `gap add --piece P --text "..."` for every difference you can see. Fix them in a new piece, `gap close --id G --by NEW --how "..."`, compare again, and repeat. When truly equal run `gap none --piece NEW --text "what I compared"`. Then `deliver --piece NEW`; if it says NOT DELIVERABLE, iterate and do not send. If you can name what a piece lacks, you already know to iterate; sending it anyway is the failure. Only if a gap cannot be fixed with the method: `deliver --with-open-gaps --reason "..."` and state the gap to the user.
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

1. **Verdict strength and date.** Log every verdict with `--strength 1-5` (1 mild, 3 clear, 5 huge like or horrible) taken from the user's own words, plus `--quote` with those words. The date is stamped automatically. A "Love it, huge like" outranks a "fine". `brief` and `distill` list stronger verdicts first and show strength and date. Never invent a strength the user's words do not support. Why: DesignPref found designers disagree a lot, and one person's own graded verdicts beat a pooled model on 20x more data.
2. **Calibrate the critic.** Run the critic on pieces the user liked and on pieces they disliked, then `tastelikeme critic calibrate`. It must pass (8/10 or more) every liked piece and fail every disliked one. It exits 1 and lists mismatches otherwise. Until it says `calibrated`, treat the critic's pass as a hint, not a gate.
3. **Log the steps of approved work.** For each piece, `tastelikeme step add --piece P --text "<what was done and why>"` as you go (brief, reference study, mockup, layout, fixes). Steps of liked pieces appear under the liked exemplars in `brief`. The process is the training signal, not only the final image.
4. **Slop check for sites.** `tastelikeme slop --file page.html` (or `--url`) reports DOM depth, repeated class sets, repeated icons and text volume. In the paper real sites average depth 10.65 against 5.65 for LLM pages, and models reuse the same icon sets and write about 5.9x less content. Treat flags as a reason to look closer and vary the structure, not as a verdict.

## Learnings from the TRACE(R) poster remake (added 2026-12-05, LIKE 5)
A near-exact code-drawn remake of a flat graphic poster earned "huge huge like". What worked:

1. **Close known gaps before the user sees it.** The first draft was held back with a listed gap set (fonts, wordmark letters, butterfly detail, orbit shape, sparkles). The fixed version got the 5. Log gaps with `gap add`, close with `gap close --by`, then `critic record` and `deliver`.
2. **Overlay-diff nudging.** Render, diff against the reference, nudge shapes by eye, repeat. Mismatch fell from 22% to 8.6% in the hardest region. Compare and nudge, never extract outlines or use the reference as a stencil.
3. **Find the real fonts.** Test free candidates against the reference text bounding boxes. Space Mono matched mono body copy within 1-2 px, Barlow Condensed Bold matched the condensed labels.
4. **Fit, do not guess, curves.** Fit ellipse parameters (centre, axes, tilt) to a reference curve. A guessed "egg shape" was wrong, plain ellipses matched. Disclose that the parameters were measured.
5. **Random edge jitter makes speckle.** For a jagged pixel look use a coarse pixel grid snap on hand-placed polygons instead.
6. **Critic scores are 0-3 composition, 0-3 palette_material, 0-2 type, 0-1 object, 0-1 story.** Say when the score is a self-score and not a fresh judge.
7. Disclose measured items (grid positions, wordmark extents, curve fits) alongside what is pure code.

## Learnings from the Internet Misfits cover remake (added 2026-12-06, LIKE 4)
A code-drawn remake of a glitch-dithered Earth cover (headline, 5x3 cell grid, textured globe) took five versions. The verdicts taught the following.

1. **Name a visual feature by what the user calls it, then study it in the reference.** The user said "red fog, white fog isn't visible", then "clouds of Earth seen from space". Look at zoomed crops of exactly that region before building it. Do not guess from the name.
2. **Reference clouds in dithered imagery are hard-thresholded masses, not soft haze.** Near two-tone cream against saturated colour, salt-and-pepper edges, short diagonal slashes, thin streaks near the limb. Build them as a threshold of layered noise (large patches + stretched streak noise + 1px and 0.5px grit), not as blended alpha.
3. **Smooth domain-warped swirls read as marbling.** They got "still horrible". Fine, fragmented, speckled streaks got "Perfect".
4. **Red haze is a colour overlay that grows toward one limb.** Blend toward the poster's red with strength rising across the disc, then put stripe and stipple textures on top so they show through.
5. **Texture goes on last.** Apply stripe interlace and stipple dither after haze and clouds so the grit sits on everything.
6. **Rotated noise leaves wedge artifacts.** Rotating a noise tile fills the corners with a flat colour. Make the tile 1.5x larger and crop the centre.
7. **Measure text extents, not shapes.** Bounding boxes of headline lines and label (x range, y range) from the reference are fine to measure. Fit the font by stretching a similar neo-grotesque (Inter Bold) to those boxes, and disclose the font is a stand-in.
8. **Check size after stroke.** Added stroke inflates cap height. Re-measure the render with the same bbox method and adjust.

## Learnings from the TYRON album cover remake (added 2026-12-06, LIKE 4)
A fully code-drawn remake of a photo-based album cover earned a strength-4 dislike ("No it sucks... You must use code drawn only at times when nothing real life is present in the image... Use photocraft and/or ai"). The hybrid rebuild earned "Bro i love it. Now this is what i want" (LIKE 4). The rule and what worked:

1. **Code-drawn rendering is only for flat graphics (type, arcs, icons) and for images where nothing real-life is present.** Any real-life element (trees, grass, people, fruit, sky, scenery) must be photocraft and/or AI-generated.
2. **Split the build per element.** Generate an AI photo plate of the real-life scene first, then draw the flat graphics on top in code at measured positions. Lighter grain over the composite ties the two layers together.
3. **Prompt the plate for composition and no text.** Name the anchors the layout needs (trunk at horizontal center, figure seated at its base) and ask for no text, so the code overlays stay legible.
4. **Measured overlays can collide with AI reality.** An arc measured from the reference crossed the AI canopy's leaves. Nudge overlay positions so text sits on sky or flat areas the way the reference does; the measured value is a starting point, not a law.
5. **Verify every text zone in zoomed crops against the reference before sending.** Side-by-side full views miss overlaps; crops caught three text collisions and one lost word.
6. **Match the reference's quirks, not just its layout.** The reference sets one credit line upside down; catching that detail required a tight crop of that zone.
7. Disclose with every delivery which parts are AI-generated and which are code-drawn, and that layout positions were measured (never traced or extracted).
