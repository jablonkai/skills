# Recipes

`S=<skill>/scripts`. Specs are for `python3 $S/sc_build.py spec.json`; paths in a spec are
relative to the spec file. Every recipe ends with the builder's report (`"ok": true`) or
`sc_verify.py doc`, plus a look at a PNG render.

## Vinyl decal from a logo, with a weeding box

```json
{"board": {"width_mm": 300, "height_mm": 200},
 "layers": [{"name": "Vinyl", "operation": "cut"}],
 "items": [
  {"name": "logo", "import": "logo.svg", "layer": "Vinyl",
   "fit": {"width_mm": 200}, "align": {"left": 30, "top": 10}},
  {"name": "word", "text": {"text": "ACME", "font": {"family": "Helvetica", "style": "Bold"},
                            "size": 100, "x": 0, "y": 100}, "layer": "Vinyl",
   "fit": {"height_mm": 25}, "align": {"center_x": 130, "below": ["$logo", 10]}},
  {"name": "weed", "tool": "generate_weed", "args": {"ids": ["$logo", "$word"], "margin_mm": 5},
   "layer": "Vinyl"}],
 "save": "out/decal.stencilcraft",
 "exports": ["out/decal.svg", {"png": "out/decal.png", "dpi": 100},
             {"dry_run": {"model": "cameo-4", "media": "vinyl"}, "stream": "out/decal.cameo"}],
 "expect": {"closed": ["cut"], "texts": ["ACME"]}}
```

`fit` scales the imported art by its real outline (not the SVG canvas) and `align` places
the measured bounds, so the word is exactly 25 mm tall and centred under the logo. The
report's log prints each `placed …` box. For heat-transfer vinyl add `"mirror": true` to the dry run (or `--mirror`).

## Stencil: text and shapes cut from a sheet, bridges, kerf

Holes are the design. Stencil-style fonts need no bridges; otherwise letters with counters
(A, B, O …) lose their islands. After building, bridge and re-assign:

```sh
python3 $S/sc_session.py --open out/stencil.stencilcraft --save out/stencil-bridged.stencilcraft \
  --step command_execute '{"command":"shapes.bridge","params":{"ids":[3],"width_mm":2.5}}'
# then put every id the bridge answered into cut:
python3 $S/sc_session.py --open out/stencil-bridged.stencilcraft --save out/stencil-final.stencilcraft \
  --step shapes_set_production '{"ids":[3,7,8],"operation":"cut"}' --then-export out/stencil.svg
python3 $S/sc_verify.py doc out/stencil-final.stencilcraft --closed cut   # no "no operation"
```

Laser-cut stencil kerf: the export keeps the outer sheet edge outside and shrinks holes by
half the kerf. That is right for the sheet's outline but makes design holes smaller; if the
holes must stay true, offset them out by kerf/2 with `shapes_offset` and delete the originals
instead of applying kerf.

## Folding card: cut outline, score fold, pen message

```json
{"board": {"width_mm": 305, "height_mm": 305},
 "layers": [{"name": "Cut", "operation": "cut"}, {"name": "Fold", "operation": "score"},
            {"name": "Pen", "operation": "draw"}],
 "items": [
  {"name": "card", "rect": [20, 20, 254, 177.8], "radius": 4, "layer": "Cut"},
  {"name": "fold", "score_line": [147, 20, 147, 197.8], "layer": "Fold"},
  {"name": "heart", "generate": {"kind": "heart"}, "box": [185, 70, 50, 45], "layer": "Cut"},
  {"name": "msg", "text": {"text": "Happy birthday", "font": {"family": "StencilCraft Single Line"},
                           "size": 20, "x": 40, "y": 110}, "layer": "Pen"}],
 "save": "out/card.stencilcraft",
 "exports": ["out/card.svg",
   {"dry_run": {"model": "cameo-4", "media": "cardstock",
                "layers": [{"layer": "Fold", "holder": 2, "force": 10},
                           {"layer": "Pen", "holder": 2, "force": 10}]},
    "transcript": "out/card-job.txt"}],
 "expect": {"operations": {"cut": 2, "score": 1, "draw": 1}, "closed": ["cut"]}}
```

The dry-run report lists one operation per layer; check that Fold and Pen use holder 2.
Both use holder 2 with no pause between them: make two streams so the person can swap the
pen and the scoring tool (`sc_verify.py dryrun … --layer Cut:skip --layer Fold:skip --out pass1-pen.cameo`,
then `--layer Pen:skip --out pass2-score-cut.cameo`).
Templates do the same quickly: `{"template": {"id": "greetings-card"}}`.

## Big design tiled onto A4 sheets

```sh
stencilcraft-cli run --in mural.stencilcraft --tile-sheet 210x297 --overlap 10 --tile-marks \
  --tile-prefix out/tiles/mural --export out/unused.svg
python3 $S/sc_verify.py tiles out/tiles/mural     # count and size of every sheet
stencilcraft-cli tile-preview --in mural.stencilcraft --sheet 210x297 --overlap 10 --marks --out out/preview.svg
```

The preview page draws each sheet upside down with the rows reversed (0.1.1): when the
person needs an overview they can trust, compose one from the tile SVGs (nest each file
in a `<g transform="translate(…) scale(…)">` cell, labelled by its file name) and say so.

By default a design must lie on the board (shapes past it warn and are not tiled). Add
`--tile-bounds artwork` (builder: `"bounds": "artwork"`) to tile the art's own extent, or set
the board to the design first (`document.set-board`). Number of sheets = ceil((W − overlap)/(sheet −
overlap)) per axis.

## Sticker sheet (print then cut)

`{"template": {"id": "sticker-sheet"}}` gives a Letter page with guide circles; place art,
then `shapes_create_sticker {ids, border_mm: 3}` (kiss-cut border, art flattened) and
export `{"print_sheet": "out/print.pdf"}` (print at 100 %) and the cut file. The guide
circles are swept into cut by later commands; the builder repairs that, and the report's
log lists each repaired shape.

## Laser: cut and engrave G-code

```json
{"board": {"width_mm": 210, "height_mm": 70},
 "layers": [{"name": "Engrave", "operation": "engrave"}, {"name": "Cut", "operation": "cut"}],
 "items": [
  {"name": "name", "text": {"text": "WORKSHOP 7", "font": {"family": "Helvetica", "style": "Bold"},
                            "size": 40, "x": 0, "y": 40, "style": "engrave"},
   "layer": "Engrave", "align": {"center_x": 105, "center_y": 35}},
  {"name": "h1", "ellipse": [13, 33, 4, 4], "layer": "Cut"},
  {"name": "h2", "ellipse": [193, 33, 4, 4], "layer": "Cut"},
  {"name": "plate", "rect": [5, 5, 200, 60], "radius": 5, "layer": "Cut"},
  {"name": "part", "tool": "shapes_make_compound", "args": {"ids": ["$plate", "$h1", "$h2"]}, "layer": "Cut"}],
 "kerf_mm": 0.15, "save": "out/plate.stencilcraft",
 "exports": [{"gcode": "out/plate.gcode", "feed": 1500, "power": 900, "engrave_power": 250, "flip_y": true},
             {"png": "out/plate.png", "dpi": 150}]}
```

- Engrave layer first and holes before the outline: jobs run in creation order.
- The compound makes the holes part of the plate, so kerf insets them (true 4 mm holes)
  while the outline grows; separate hole shapes would grow instead.
- `flip_y` for a GRBL laser whose origin is front-left (y up); leave it out for a top-left
  origin. Say which you chose. Check the report's `operations`, `powers` and `extent`.
- Filled-font engraving traces outlines; add `generate_fill` on the text for solid letters.
  Accented names need a filled font: the single-line font draws `?` for `Á`.

## Trace a picture into a cut file

```sh
stencilcraft-cli trace --in photo.png --out out/traced.stencilcraft --threshold 45 --despeckle 20 --smoothing 2 --dpi 150
python3 $S/sc_verify.py doc out/traced.stencilcraft      # contours, bounds
python3 $S/sc_verify.py render out/traced.stencilcraft out/traced.png --dpi 100
```

`--mode outer` keeps outlines only; `--remove-background 10` clears a plain background
first; `--hue 0:30 --min-saturation 40` traces one colour. Tune threshold until the render
shows the intended shapes, then add them to a spec with `"import"`.

## Edit an existing file

```sh
python3 $S/sc_verify.py doc design.stencilcraft            # ids, layers, operations
python3 $S/sc_session.py --open design.stencilcraft --save out/design-v2.stencilcraft steps.json \
  --then-export out/design-v2.svg
python3 $S/sc_verify.py diff design.stencilcraft out/design-v2.stencilcraft
```

steps.json: `[{"tool": "shapes_offset", "args": {"ids": [4], "distance_mm": 2}, "as": "border"},
{"tool": "shapes_move_to_layer", "args": {"ids": ["$border"], "layer": 1}}]`.

## Cutter dry run and hand-over

```sh
python3 $S/sc_verify.py dryrun out/card.stencilcraft --model cameo-4 --media cardstock \
  --layer Fold:tool=2,force=10 --layer Pen:skip --out out/card.cameo
```

Report the header lines (media, force, speed, mat, one line per layer, cut area). The
person sends it themselves, e.g. `stencilcraft-cli cut --in out/card.stencilcraft
--model cameo-4 --media cardstock --layer Fold:tool=2,force=10 --device usb`.
