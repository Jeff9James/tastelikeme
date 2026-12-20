# RETICLE — build kit for the poster series

The UFO startup poster series, kept here so a later variant can be built without
re-deriving the palette, the type, the chart or the dot screen.

RETICLE is a fictional sky-survey company: twelve instrument sites, one volume of
sky, a record of everything that crossed it. Posters are numbered (`POSTER NO. 014`,
`NO. 015`) and carry the same corner metadata, the same three colours and the same
voice. Only the idea and the composition change between pieces.

## What is in here

| File | What it is |
|---|---|
| `tokens.css` | The palette and the three type roles. Copy, do not re-measure. |
| `base.css` | Poster frame, corner metadata, tag, grain overlay, micro/CTA classes. |
| `tpl/015.html` | The 015 template. Everything is placed in absolute px on a 1080x1350 canvas; `{{SPHERE}}` is the one computed slot. |
| `make.py` | Generates the computed SVG (all-sky sphere, contour map, signal trace) and writes `out/*.html` from `tpl/*.html`. |
| `build.py` | Renders `out/*.html` with headless Chrome at device scale 2, so the PNG is 2160x2700. |
| `gen_assets.py` | Rebuilds the object and texture assets from `assets/craft.png`. |
| `bitmap_fx.py` | The dot-matrix / ASCII / duotone / grain script. Every texture comes from this, never from CSS filters. |
| `assets/` | The hull at five treatments, the ASCII terrain field, contour and trace data. |
| `fonts/` | The four families, self-hosted as woff2 (see Type). |
| `out/poster-015-preview.jpg` | The delivered piece at 1080 wide, for judging a new variant against. |

## Palette

Three colours, held fixed across the series. Nothing else is allowed in.

```
paper      #E7E7E5   ground, 55-80% of the canvas
ink        #21201E   type, diagrams, and the ground of a dark variant
chartreuse #DDE2AD   the only accent, 5-15%: tag block, CTA block, the marker on the object
```

Greys in `tokens.css` are derived from those two and are used only for hairlines
and secondary mono text. The accent never becomes a large field and never a text
colour on a coloured ground.

## Type

Three roles, three families, nothing else:

- **Martian Mono 500** — the hero. Uppercase, 55px, tracking -0.02em. Also the `[015]` tag.
- **IBM Plex Mono 400** — every instrument label, the corner metadata, tables. Uppercase, +0.1em tracking, 10.8px.
- **Newsreader 400** — the one serif sentence that carries the idea, 21px.
- **Inter Tight** — available for body copy in other modes; unused in 015.

The woff2 in `fonts/` were pulled from Google Fonts (all four are OFL). `local.css`
and `newsreader-local.css` are the @font-face blocks as served, with the files
renamed. If a font ever looks like a fallback, that is why: the render needs these
files next to the CSS.

## Medium

Code draws everything flat: the chart, the type, the rules, the tables. The object
and the terrain are dot screens made by `bitmap_fx.py` from a rendered hull, not CSS
filters and not a placeholder. Nothing photographic appears in the series, so
PhotoCraft and AI are not needed for a piece of this kind; the moment a variant needs
a real-life element (a landscape, paper, a person), that element goes to PhotoCraft
or AI and only the flat parts stay in code.

## Build

```bash
python3 gen_assets.py     # only when craft.png or the textures change
python3 make.py           # tpl/*.html + computed SVG -> out/*.html
python3 build.py          # out/*.html -> png/*.png  (2160x2700)
```

`build.py` serves this directory and opens `/out/<name>.html`. Serve from here, not
from the repo root: the pages reference `../tokens.css`, `../fonts/` and
`../assets/`, and a server rooted higher up will 404 those and silently render the
poster with no palette at all (dark page, invisible type).

## The pieces so far

- **014** — technical poster: the craft held in a chartreuse bracket, seven rim ports, a 1:1 detail inset redrawn as a clean line detail. The one he approved.
- **015** — the whole sky as a survey chart: engraved all-sky dome bleeding off the right edge, azimuth ticks, elevation circles, the craft reduced to a small dot screen on its pass track under a reticle crosshair, array numbers down the left.

## What the next variant should change

The idea, not the words. Changing the copy across one layout is not a variant.
Ideas that fit the same palette and system and were scoped but not built: the pass
log as the whole poster, a field-guide plate of known objects against the unresolved
one, a contact sheet of six frames, an exploded instrument site, a signal trace.

## Known gaps

- `assets/craft.png` is the rendered hull, but the implicit-surface script that produced it was not kept. It is baked in: the masks, the halftone and the inverted screen all derive from it, so the object can be re-treated but not re-posed. If a variant needs another angle, the hull has to be drawn again (two ellipses, a dome, seven rim lights, blur 1.7 and a 5-tap smear).
- The sphere, contour and trace SVGs in `make.py` are the ones used by 015 and the unbuilt variants. They are data-shaped for this canvas; a different aspect ratio means re-checking every label position.
- The chart labels sit on paper-coloured chips (`.lbl`) so they never sit on a grid line. Keep that if you add labels.
