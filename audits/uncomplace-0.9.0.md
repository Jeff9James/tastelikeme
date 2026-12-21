# uncomplace: canon audit of the shipped UI

Serial 15, 2026-12-21. Audited `github.com/Jeff9James/uncomplace` at `fdb1f63` (0.6.0 / 23).
No app code was pushed. This is the eval: what is off, measured, with the fix.

## How this was judged

Sources, in the order they were read:

- `store/constraints.md` in the private canon (rules 1-61; the ones that bind here are quoted below by number).
- `canon-spec/canon-spec.json` plus `canon-spec/measure.py`, the canon's own ruler, run on the app's renders.
  Ranges used: `texture_energy_flat` >= 1.6 (no flat fills), `max_void_band` <= 0.06 (dead space),
  `min_data_font_px` >= 14, `min_data_font_weight` >= 500, `min_text_contrast` >= 4.5, `headline_to_body_ratio` >= 3.5.
- The app's own `docs/TYPE-SCALE.md`, `docs/THEMES.md`, `docs/INTERACTION-RULES.md`, checked against the code.
- `docs/screenshots/*.png`, which are real Compose renders (Robolectric + Roborazzi), at 2 px per dp on the home shots.
- His standing visual rules from memory: no flat fills, asymmetric padding, no light weights, no tiny text,
  mature type, one accent, detail in the background.

What I could not verify, stated plainly:

- **The icons in those renders are test fixtures**, flat colour squares (`sampleIcon(color)` in the screenshot tests).
  Any palette, hue or accent reading off those images is invalid, so I did not use them for colour judgement.
  Colour judgement here comes from the themeset JSON values and from measured text contrast, not from the fixtures.
- **No new renders.** There is no Android SDK in this environment, so every number below comes from the
  committed screenshots plus the source tokens. Nothing has been run on his phone.
- **`settings-full.png` is stale.** It shows `0.4.1 (20)` and `0,0%`; the build is `0.6.0 (23)` and the source
  already formats with `Locale.US`. Screenshots need re-rendering before anyone judges the settings page again.

## Scoreboard: the canon's ruler on the app's own renders

| Theme | texture_energy_flat (min 1.6) | max_void_band (max 0.06) | Verdict |
| --- | --- | --- | --- |
| Default | 1.09 | 0.384 | both fail |
| Material You | 1.10 | 0.384 | both fail |
| Cyberpunk | 1.13 | 0.513 | both fail |
| Glassmorphism | 0.91 | 0.331 | both fail |
| Hacker terminal | 0.49 | 0.441 | both fail |
| TUI retro | 0.97 | 0.466 | both fail |
| Pixelated | 0.93 | 0.399 | both fail |
| Instrument dark | 1.31 | 0.525 | both fail |
| Instrument light | 2.21 | 0.524 | texture passes |
| Windows XP | 0.98 | 0.601 | both fail |

Two canon rules fail on every theme: the ground is flat (rule 3, rule 14) and the bottom 33-60% of the screen
is dead space (the canon's dead-space ruler, built after the rejected Naqi hero left a hole at 0.29).

## P0: breaks a rule he has stated repeatedly, cheap to fix

### A1. The clock is set in a light weight

- **Off:** `displayMedium` is 300 weight and the clock uses it (`Type.kt`, `HomeScreen.kt` clock styles).
  The 8:41 on every large-clock theme is a 96sp light face, measured cap height 144 px at 2 px/dp.
- **Canon:** rule 10, "Never use light or thin weights for any text"; rule 5. Thin text is his most repeated complaint.
- **Fix:** `displayLarge/Medium/Small` and `headlineLarge` to `role(500, ...)` minimum, and the clock to 550.
  Keep the size; change only the weight axis. Re-render and confirm the clock still reads as display, not as body.

### A2. A second type family is in the app through the system mono

- **Off:** `FontFamily.Monospace` is used in five places: the mono clock (`HomeScreen.kt:245`), the `"mono"` label
  treatment (`AppTile.kt:111`), the theme-picker paste box and schema (`ThemePickerScreen.kt:189, 228`), and the
  preview clock (`HomePreview.kt:206`). On a device that resolves to the platform mono, not to Allo and not to Silkscreen.
- **Canon / own doc:** `TYPE-SCALE.md` rule 1, "There is no second family anywhere, including fallback"; and
  `THEMES.md` says Pixelated, TUI and Hacker terminal use the dot-matrix face, which is Silkscreen, shipped at `res/font/pixel.ttf`.
- **Fix:** replace all five with `PixelType` (Silkscreen). For the paste box and schema, Silkscreen at 12sp is wrong for
  a code block, so either drop those to Allo `bodySmall` or ship a second licensed mono and declare it in `TYPE-SCALE.md`.
  Do not leave a silent platform fallback in the design.

### A3. Every theme's `grid.spacingDp` is dead

- **Off:** `Themeset.Grid.spacingDp` is parsed, stored and documented (`Themeset.kt:77, 120, 196, 282`) and read by
  nothing. `HomeScreen.kt` sets `horizontalArrangement = Arrangement.spacedBy(4.dp)`. So Windows XP, documented as
  "no horizontal spacing", renders at 4dp, and Hacker terminal and Instrument, which ask for 8dp, get 4dp.
- **Canon:** rule 1 of the design rules, a theme is the whole look; a declared field that does nothing is the app lying about itself.
- **Fix:** `horizontalArrangement = Arrangement.spacedBy(themeset.grid.spacingDp.dp)` and clamp it at 0-16dp.
  Re-render XP, Hacker terminal and Instrument; they should look different from each other afterwards.

### A4. Padding is symmetric everywhere

- **Off:** the home grid uses `contentPadding(start = 12.dp, end = 12.dp)`; settings sections use
  `padding(horizontal = 16.dp)`; the picker uses `horizontal = 8.dp`. Measured on a 720 px render: first ink at
  x = 47-53 px and the last at x = 667-678, so the two sides match within a few pixels.
- **Canon:** rule 2, "Padding is intentional and asymmetric. No symmetric margins on all sides."
- **Fix:** asymmetric content padding, for example `start = 20.dp, end = 12.dp` on the grid and `start = 20.dp, end = 16.dp`
  in settings, with the section rules and the header running to the end edge. One number per screen, no other change.

## P1: the canon ruler fails, medium cost

### A5. Nine of ten themes have no texture on the ground

- **Off:** measured `texture_energy_flat` 0.49-1.31 against the canon floor of 1.6. Only Instrument light passes (2.21).
  The default theme is a blurred wallpaper under a scrim: a flat fill with a gradient.
- **Canon:** rule 3, "No flat fills: surfaces carry a texture or linework primitive"; rule 14, "Background detail must be
  visible at normal view"; rule 4, backgrounds get the same craft as the foreground.
- **Fix:** add a `ground.texture` token to the themeset (`grain | hatch | dither | dot | none`) and draw it over the
  wallpaper and under the grid: a tiled 128px grain at 6-8% alpha, or a 1px hatch at 4% at 8px pitch. Target
  `texture_energy_flat` >= 1.6 on every theme. This is the single biggest gap in the whole app against his taste.

### A6. The lower half of every home screen is empty

- **Off:** last ink at y = 985 of 1600 on Default, so 38% of the screen is bare; Instrument and Windows XP are 60%.
- **Canon:** the dead-space ruler; rule 14.
- **Fix:** the empty region is a design element, not a leftover. Two moves that fit a launcher: (a) let the texture and
  lattice run to the bottom edge so the space is crafted, and (b) put a real, quiet bottom register there, for example
  a hairline rule with the app count and the date in 11sp tracked caps, both real data. Do not invent a widget.

### A7. Icon labels are below the canon floor, and wide tracking breaks names

- **Off:** labels are 12sp/500 in Allo (25px line at 2 px/dp) and 11sp in Silkscreen (14px cap). Canon floor is 14px at
  500 weight. With `labelStyle: "wide"` the tracking is 0.12em (`AppTile.kt:113`), which at 6 columns truncates names:
  the six-column render shows "Lightro...", "Wellbei...", "Play St...", "Instagr...", "WhatsA...".
- **Canon:** rules 5, 10, 9 (mature type, no tiny text); the app's own promise in `THEMES.md`, "Names are never broken".
- **Fix:** `labelLarge` to 13sp/550 as the floor for a 4-column grid and 12sp only at 5-6 columns; cut the wide tracking
  from 0.12em to 0.04em and get the difference from weight instead of spacing. Then re-run the six-column render:
  every name should fit, or wrap to two lines, with no ellipsis above the 8sp floor.

### A8. The date sits in the middle of the scale

- **Off:** the date under the clock is `titleMedium`, 18sp at 450 weight (measured 35px including descenders),
  which sits between a 96sp clock and a 12sp label.
- **Canon:** style study 4, "giant vs tiny, nothing between"; `headline_to_body_ratio` >= 3.5.
- **Fix:** set the date as a micro label: 11sp, 600, +0.08em, uppercase, so the page reads 96 / 11 / 12 and the jump is real.

## P2: screen by screen

### A9. Theme picker: three accents in one row and unreadable thumbnails

- **Off:** "Paste a themeset", "Copy this themeset" and "Schema" are three equal orange text buttons, and "Applied" is a
  fourth orange mark on the same screen. Canon wants the accent in one major place.
  The previews are 78x104dp renders of each theme's own home screen, so a four-column grid gives each cell about 18dp
  and the 12sp labels land near 2sp: grey mush, which is exactly the illegible text the canon rejects.
- **Fix:** one filled accent button (Paste), the other two as `onSurfaceVariant` text buttons, "Applied" as a hairline
  outlined chip. In the thumbnail, draw the grid's icon blocks and label bars at the theme's own pitch instead of real text,
  so nothing illegible is on screen.

### A10. Settings: hierarchy is flat and the screenshot is stale

- **Off:** `ValueRow` pairs `titleSmall` (14/500) with `bodyLarge` (16/500), so the label is smaller than its own value.
  Section headers are 12/700, four rows of everything at 14-16sp: no 4-5 level hierarchy with big jumps.
  The committed screenshot shows `0.4.1 (20)` against a 0.6.0 build.
- **Fix:** label 14/600 `onSurface`, value 12/500 `onSurfaceVariant` in tracked caps (or value first at 18/550 for the
  numeric rows); section header to 11/700 at +0.10em. Re-render all screenshots from 0.6.0.

### A11. Widget picker: size labels do not sit on a baseline

- **Off:** the two-column stagger puts "2x2" and "4x2" below and to the right of their previews while "2x1" sits directly
  under its own. The eye reads four labels at four different offsets.
- **Fix:** fixed-height preview cell per widget group with the size label pinned under it at one baseline, and one
  column pitch for both columns.

### A12. Instrument: the lattice is too faint and one-line labels truncate

- **Off:** dot lattice at `alpha = 0.09` scores 1.31 against the 1.6 floor, so the panel reads as black, not as printed.
  At 4 columns the one-line caps truncate: "ADOBE LIG...", "DIGITAL W...", "GOOGLE P...".
- **Fix:** lattice to 0.16 alpha at 6dp pitch; give Instrument `labelLines: 2` or a shorter display label, and keep the
  0.16em tracking only where the name fits.

### A13. Glassmorphism cannot promise readable labels

- **Off:** scrim 0.08 over the wallpaper, with labels at 12sp. The render passes because the fixture wallpaper is dark;
  a bright photo behind 12sp white at 8% scrim will not hold 4.5:1.
- **Fix:** keep the glass on the sheet, but give the label register its own ground: a 24dp gradient scrim behind each
  label band, or raise the whole scrim to 0.25. Verify with a white and a black wallpaper render.

### A14. Material You gives up accent discipline

- **Off:** `dynamicDarkColorScheme` derives every container colour from the wallpaper, so the "ground + ink + one accent"
  rule cannot hold, and two Material You screens on two phones share no palette.
- **Fix:** take only `primary` from the system palette and build the rest from the theme's own neutral ground and ink.
  That keeps the promise of Material You (the phone's colour) without the five-hue container set.

### A15. The settings door is not visible in any home render

- **Off:** `SettingsRing` draws a 22dp cog at 0.7 alpha in the top-right band. It is not visible in any of the ten home
  screenshots. That may be a Robolectric drawable gap rather than a device bug, but nobody has confirmed the door exists on a screen.
- **Fix:** check on a device. If it is genuinely that quiet, it needs a deliberate mark, not 70% of an icon on a wallpaper.

## What already passes, so nobody churns it

- **Text contrast.** Measured against each label's own local background: Default labels 11.65:1, clock 9.56:1, date 6.07:1;
  Pixelated 11.53 and 6.33; Windows XP 6.61; Instrument dark 15.60, light 12.48. All clear WCAG AA; the date is the only
  value under the canon's 7.0 target.
- **No collisions, no overflow.** No text crosses a rule or leaves its cell in any render.
- **No invented numbers.** The performance rows read real `FrameStats` and `StartupTiming` values, and the version comes
  from `BuildConfig`, not a constant. The comma decimal in the old screenshot is already fixed in source.
- **Two-line labels wrap properly** and hold their row height, which is the harder case.
- **Icon masks are consistent** across every theme; the squircle, square and rounded masks all clip real artwork the same way.
- **Instrument light** is the one theme whose ground already carries craft (2.21).

## Re-check after fixes

1. Re-render every screenshot from 0.6.0 plus the fixes, and re-run the canon ruler on the home renders:
   `python3 measure.py 'docs/screenshots/home-*.png' shots.json`, then confirm `texture_energy_flat` >= 1.6 on all ten
   and `max_void_band` down to 0.2 or better (a phone cannot reach 0.06 with 12 apps, and the canon README says so for 390x844).
2. Confirm `spacingDp` changes XP, Hacker terminal and Instrument visibly differently.
3. Grep `FontFamily.Monospace` returns nothing.
4. Six-column render: no ellipsis above 8sp, and no name broken mid-word.
5. Settings screenshot shows `0.6.0 (23)`.

## Canon logging

Verdicts are his, and none has been given for this app, so nothing is logged as a verdict (rule 33: never log a verdict
the user did not give). What is ready to apply against the canon store, once the lead has the push token:

- `tastelikeme step add --piece uncomplace-ui-audit-20261221 --text "audited 10 home themes, settings, theme picker and widget picker against the canon ruler and constraints"`
- one `gap add` per finding above, `--medium code`, region = the screen and element, text = the measured number and the fix.

The gap list is in `canon-gaps.jsonl` beside this file, one object per finding, in the same fields.

## Re-check at 0.9.0 (2026-12-21 10:05, commit 2258e85)

Main moved from 0.6.0 (fdb1f63) to 0.9.0 (2258e85): 164 files, 22k lines, and every home screenshot re-rendered.
The ruler was re-run on the new renders.

| Theme | texture_energy_flat (min 1.6) | max_void_band (max 0.06) | texture style |
| --- | --- | --- | --- |
| Default | 1.37 | 0.055 | none |
| Cyberpunk | 4.60 | 0.065 | scanlines 0.05 |
| Glassmorphism | 0.73 | 0.070 | none |
| Hacker terminal | 3.92 | 0.064 | scanlines 0.07 |
| Instrument dark | 1.22 | 0.094 | dots 0.09 |
| Instrument light | 2.33 | 0.094 | dots 0.09 |
| Material You | 1.37 | 0.058 | none |
| Panel dark | 1.21 | 0.051 | dots |
| Panel light | 2.34 | 0.051 | dots |
| Pixelated | 5.14 | 0.043 | checker 0.05 |
| TUI retro | 2.33 | 0.149 | grid 0.06 |
| Windows XP | 2.43 | 0.400 | none |

Closed, verified in code and in the new renders:

- **A1 light weights.** `displayLarge/Medium/Small` and `headlineLarge` are now 500 (`Type.kt:90-93`); the clock reads heavier.
- **A3 dead `spacingDp`.** Now `columnSpacingDp`, applied at `HomeScreen.kt:451` with a comment naming the old hardcoded 4dp.
- **A7 label size and tracking.** `labelLarge` is 13sp/550 (`Type.kt:110`), `wide` tracking is 0.04em and `mono` 0.05em (`AppTile.kt:126-127`). The six-column render now shows "Digital Wellbeing", "Google Play Store", "Adobe Lightroom" and "WhatsApp" in full, with no ellipsis in either theme.
- **A8 date in the middle of the scale.** Now `labelSmall` 11sp at +0.08em uppercase (`HomeScreen.kt:392-402`), and the render reads MONDAY 21 DECEMBER.
- **A6 dead space, mostly.** Void band is 0.043-0.094 on eight themes, against 0.33-0.60 before. Two remain: Windows XP 0.400 and TUI retro 0.149.
- **The stale screenshot.** `settings-full.png` has been re-rendered.

Partly closed:

- **A2 second family.** The design surfaces are clean: the clock and the labels no longer use `FontFamily.Monospace`. The remaining five uses are the JSON library, the JSON prompt, the Pie editor, Flow and the JSON renderer, which are code blocks and a fair place for a mono. But `TYPE-SCALE.md` still says "no second family anywhere, including fallback", so the doc and the code disagree. Declare the mono as the editor face, or set those blocks in Allo.
- **A5 flat ground.** There is now a texture system (`ui/components/Texture.kt`, a `texture` block in the themeset with style, alpha and scale), and six themes use it: cyberpunk 4.60, hacker 3.92, pixelated 5.14, TUI 2.33, panel light 2.34. Three themes still set `style: none` and score below the floor: Default 1.37, Glassmorphism 0.73, Material You 1.37. Note that Default's 1.37 comes from a screen full of icons, not from the ground: the ground itself is still a flat blurred wallpaper under a scrim. Instrument's dots at 0.09 alpha still score 1.22 in the dark palette.
- **A10 settings hierarchy.** Section headers are still 12sp `labelMedium`, and `ValueRow` still puts a 14sp label above its own 16sp value (`SettingsScreen.kt:510-516`). The screen has also grown five new sections (Screen filter, Pie, Flow, Notification rules, JSON) at the same 14-17sp band, so the flat hierarchy is now more visible than when it was first reported.

Still open:

- **A4 symmetric padding.** One `edgePaddingDp` (12dp default) is used for both start and end (`HomeScreen.kt:443-445`, `Themeset.kt:480`).
- **A9 theme picker.** Still three equal orange text buttons (Paste, Copy, Schema) plus an orange APPLIED, and the 78x104dp thumbnails still draw real 12sp labels at about 2sp.
- **A11 widget picker baselines.** The 2x2 size label still sits about 70px below its own preview while 2x1 sits directly under its own, so the four sizes read on four baselines.
- **A12 Instrument.** `labelLines: 1` still truncates at four columns, and the lattice is still 0.09.
- **A13 Glassmorphism.** Scrim is still 0.08 with 12sp labels.
- **A14 Material You.** Still `dynamicDarkColorScheme` for the whole scheme.
- **A15 settings door.** Still 22dp at 0.7 alpha; still unconfirmed on a device.

New surfaces that this audit does not cover, because they landed after it: the Pie ring and its editor, the JSON library, prompt and app screens, Flow, the screen filter and veil, notification rules, the icon packs, the panel theme and the setup card. Those need their own pass against the canon; the same ruler applies to their renders.
