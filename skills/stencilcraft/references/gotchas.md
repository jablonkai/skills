# Gotchas (StencilCraft 0.1.1)

Each found while building this skill, with the fix.

## Operations and layers

- **Shape-adding commands add earlier shapes to the cut operation.** `generate_shape`,
  `generate_weed`, `generate_registration`, `text_add`, `shapes_offset`, `shape.add-*` and
  templates (the sticker-sheet guide circles) can leave a score, draw or guide shape in its
  own operation *and* in `cut`. The SVG then shows it in two groups and a cutter would cut it.
  Fix: `shapes_move_to_layer` it to its layer again, or `shapes_set_production {ids,
  operation}` (it leaves every other operation). `sclib.repair_memberships` does this after
  every script run; `sc_verify.py doc` reports "is in two operations".
- **Layers and operations are separate lists.** A layer made with `layer.add {name,
  operation}` brings its own operation of that name. New shapes go to the *top* layer
  but into an operation of their own kind (rect: cut, score line: score, single-line text:
  engrave), so the top layer can hold shapes of another operation.
  `shapes_move_to_layer {ids, layer: INDEX}` makes layer and operation agree; it takes an
  index, not a name.
- **`document.new` has a layer `base` without operation**; `layer.remove {index: 0}` while
  it is empty. Templates bring named layers (`cut`, `score` kind engrave, `guide` …).
- **`shapes.bridge` leaves the new pieces in no operation** (they are neither exported nor
  cut): `shapes_set_production {ids: <every id it answered>, operation: "cut"}` after it.
  `sc_verify.py doc` reports "has no operation". It refuses shapes with no island.
- **`shapes.duplicate` copies in place** (dx/dy default 0): two identical paths, cut twice.

## Geometry

- **Board y grows down** (SVG, PNG, `x, y` = top-left), but replicate commands are y-up:
  `side: above`, `axis: vertical` (array) put copies at larger y, which is visually below;
  `shapes_mirror_copy side: below` lands above. Check with `query_dimensions`.
- **`shapes.align` needs at least two shapes**, even with `to_board: true`. To centre one
  shape on the board, compute and `shape.set-bounds` / `transform_each {dx_mm, dy_mm}`.
- **`shape_pathfinder` replaces the sources with new ids**; `shapes_weld` keeps the first id.
  Use the ids the answer returns.
- **A hole drawn as its own shape grows with the kerf** (it is treated as a part, so its
  path moves outward: a 4 mm hole cuts at about 4.3 mm). Combine outline and holes with
  `shapes_make_compound` first: then holes are inset and come out true. Save and reopen
  after the compound (the builder does).
- **Kerf assumes the inside of every closed path is the kept part** (outlines grow, holes
  shrink). For a stencil, where the holes are the design, that makes the holes smaller by
  the kerf: say so, or offset the hole shapes yourself with `shapes_offset`.
- **`kerf_apply` sets `apply_to_exports: true`** in the file: later `run` and MCP exports
  of that file are offset even without `--apply-kerf`. `document.new` and templates keep the
  previous kerf in the session.
- **G-code uses document coordinates as they are** (y down, origin top-left of the board).
  On a laser whose origin is bottom-left the job comes out mirrored top to bottom (accents
  under the letters). Builder: `{"gcode": …, "flip_y": true}` mirrors the design about its
  own centre for that export only. By hand: `transform_each {ids: all, scale_y: -1}`, export,
  then the same flip again (`edit.undo` with a params object is refused). Run a low-power
  frame first either way.
- **Engraved filled text is traced as outlines only.** For solid letters add
  `generate_fill {ids, pattern: "lines", spacing_mm: 0.1}` (engrave hatch).
- **Jobs run in creation order**: operations in the order they were made, shapes in the
  order they were added. Create the engrave layer first and holes before outlines, so
  parts do not drop before they are marked or pierced.
- **Hidden shapes, hidden contours and template layers are not exported or cut.**

## Text and import

- Text `x, y` is the first baseline, not the top-left, and `size` is the em in points:
  bold sans capitals are about 0.25 × size mm tall (25 mm ≈ 99 pt). `alignment: centre`
  is off by the side bearings (~0.5 mm). Measure with `query_dimensions` and scale/move;
  the builder's `fit` and `align` do exactly that.
- An unknown font family is refused; a missing style takes the nearest. List with `text_fonts`.
- **"StencilCraft Single Line" is printable ASCII only**: `Á`, `ő`, `€` draw as `?` without
  any error. For accented text use an installed filled font (`text_fonts`) with
  `style: "engrave"` (a laser fills it) or cut it, and render a PNG to check the letters.
- `weld: true` merges overlapping letters (script fonts) into one outline; ignored for the
  single-line font.
- SVG `<text>`, fills, masks and embedded images are dropped on import (stderr warning).
  Convert text to paths first. Only path geometry is read.
- Without `--fit-page` an import is 1:1 and the CLI makes the board the art's size; with it,
  art is scaled to the board (or WxH).
- A raster import is placed at 96 dpi by default: pass `dpi` for its real print size. `trace`
  keeps the image in the file (rendered by PNG export, never cut); `trace-image` does not.

## Export and machines

- **After `shapes_make_compound` in a session, every export fails** with "operation 0 (cut):
  member N is not a shape or image". Save, `doc_open` the file, then export.
- **`tile-preview` draws each sheet mirrored top to bottom** (`scale(0.25 -0.25)`) and the
  first row at the bottom. Use it only as a count overview; check sheets with
  `sc_verify.py tiles` and the tile SVGs.
- With `--tile-sheet`, `run` writes `PREFIX-NN.svg` and not the `--export` file. A warning
  is given when shapes extend past the board: tiling covers the board only, unless
  `--tile-bounds artwork` (0.1.1) is given.
- `export_gcode` skips score, draw and other operations without a laser driver (a warning
  per operation); `--preview` / `sc_verify.py gcode` shows what was emitted.
- `export_print_sheet` refuses "nothing to print" unless something is print-then-cut or
  flattened (`shapes_create_sticker`, `shapes_flatten`).
- PNG/JPEG renders draw cut, score and draw alike in red (engrave blue): they show
  geometry, not which blade or pen. Use the SVG's `data-kind` groups (`sc_verify.py svg`).
- **A dry run without `layers` cuts every layer with holder 1 at one force** (an open score
  line was even emitted twice). Give each non-cut layer an entry: `--layer Fold:tool=2`,
  `--layer Pen:skip`, or MCP `layers: [{layer: "Fold", holder: 2, force: 10}]`. `pen` is a
  top-level flag, not a layer field. Unknown layer names are refused, listing the real ones.
  Layers given the same holder and settings are reported as one row under the first name
  (Fold "28 paths" = fold plus pen text); give them different forces to see each.
- **Score tool and pen both in holder 2 run back to back with no tool change.** Make two
  streams: `--layer Cut:skip --layer Fold:skip --out pass1-pen.cameo` and `--layer Pen:skip --out pass2.cameo`.
- Values outside a machine's documented limits are refused, never clamped. A design
  larger than the cut area or mat is refused at dry run; the board itself is not checked.
- `machines` ids (`cameo-4`) differ from `production_mats` profile ids (`silhouette-cameo`).
