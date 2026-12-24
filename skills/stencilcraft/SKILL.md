---
name: stencilcraft
description: 'Automate StencilCraft, the cutting-prep app for vinyl and paper cutters (Silhouette, Cricut, Graphtec) and lasers, headless with stencilcraft-cli: build cut files from a spec (shapes, live or single-line text, imported SVG/DXF/PDF art, traced images) on cut, score, draw and engrave layers; edit .stencilcraft or .studio files (offset, weld, weeding boxes, stickers, registration marks); apply kerf; export SVG, DXF, PDF, PNG and laser G-code; tile big designs onto sheets; and dry-run a cutter job without touching hardware, read back every time. Use when the user mentions StencilCraft, stencilcraft-cli or a .stencilcraft file, or wants a stencil, vinyl decal, sticker sheet, card with fold lines, laser G-code or cutter job prepared: "make a vinyl decal of this logo with a weeding box", "tile this stencil onto A4 sheets", "dry-run this for my Cameo 4". Not for illustration (vectorcraft, inkscape), 2D CAD drawings (cadcraft, qcad) or PCBs (kicad).'
summary: "automate StencilCraft headless with stencilcraft-cli — cut files from a spec with shapes, live text, imported art and traced images on cut, score, draw and engrave layers, offsets, welds, weeding boxes, stickers and kerf, SVG/DXF/PDF/PNG and laser G-code export, sheet tiling with marks, mat layout and cutter dry runs that never touch hardware, read-back verified"
category: design-automation
compatibility: "Built for StencilCraft 0.1.1 and stencilcraft-cli 0.1.1 on macOS; helper scripts need Python 3.9+. Pre-1.0, so command ids and outputs may change."
risk: medium
tags: [stencilcraft, cutting, vinyl, stencil, silhouette, cricut, laser, gcode, svg, dxf, headless]
license: GPL-3.0-only
metadata:
  version: "1.1.0"
  author: "Tamás Jablonkai"
---

# StencilCraft via stencilcraft-cli

StencilCraft prepares cut files: closed paths on a board (mm, **y grows down**), each shape in
one *operation* (cut, kiss-cut, die-cut, score, draw, engrave, perforate, print-then-cut,
guide) and on one *layer*. The native `.stencilcraft` file is plain JSON (format v2).
`stencilcraft-cli` exports, tiles, imports, traces and dry-runs; `stencilcraft-cli mcp` is a
headless session with ~134 tools for everything else. Verified against
**StencilCraft 0.1.1 / stencilcraft-cli 0.1.1**; pre-1.0, so look ids up rather than guess.

```sh
command -v stencilcraft-cli || ls ~/.local/bin/stencilcraft-cli
stencilcraft-cli --version        # `stencilcraft-cli help` prints every subcommand
```

## Nothing is sent to a cutter

`stencilcraft-cli cut` is a **dry run** unless `--device` is given; the MCP server has no
send method at all. Never pass `--device` (usb, serial, tcp, file or stdout): a real send
is the person's own step at their machine. Prepare the job, show the dry run, and hand over
the file plus the command for them to run. The scripts refuse `--device`.

## Pick the route

| Task | Route |
|---|---|
| New design: shapes, text, imported art, traced image, layers, exports | `scripts/sc_build.py spec.json` |
| Edit an existing .stencilcraft / .studio (offset, weld, weed box, replicate…) | `scripts/sc_session.py --open IN --save OUT steps.json` |
| Export one file to SVG/DXF/PDF/PNG/G-code, apply kerf | `stencilcraft-cli run --in F [--apply-kerf MM] --export OUT` |
| Tile onto sheets | `run --in F --tile-sheet 210x297 --overlap 10 --tile-prefix P --tile-marks --export x.svg`; `tile-preview` for one overview page. `--tile-bounds artwork` (preview: `--bounds`) tiles the art instead of the board |
| Import SVG/DXF/PDF/EPS/AI or trace an image to a new file | `stencilcraft-cli import`, `trace` (see [cli.md](references/cli.md)) |
| Dry-run for a cutter | `scripts/sc_verify.py dryrun F --model cameo-4 --media vinyl --layer Fold:tool=2` |
| Read back, compare, render | `scripts/sc_verify.py doc / diff / svg / gcode / tiles / render` |
| Find a tool | `scripts/sc_tools.py WORD…`, `--name TOOL` for its arguments |

## Scripts

`S=<this skill>/scripts`; run as `python3 $S/<script>`. Standard library only, each with a
full `--help`.

- **`sc_build.py`**: spec → document (board or template, layers with operations, items:
  rect/ellipse/polygon/star/path/score_line/text/generate/import/trace or any MCP `tool`
  with `"$name"` id references), kerf, save, then reopens it and runs every export
  (svg, dxf, pdf, png, gcode, tiles, tile_preview, print_sheet, dry_run). Reads the file back
  and checks `expect` (shape and operation counts, closed cut paths, texts, inside the
  board), that no shape sits in two operations, and that a dry run names every non-cut layer.
  Exit 1 lists the problems. `--dry-plan` validates only. Spec format: its `--help`.
- **`sc_session.py`**: tool calls in one session on an opened file; `$label`/`$1` refs;
  repairs double operation membership before saving; `--then-export`.
- **`sc_verify.py`**: `doc FILE` (layers, operations, per-shape bounds, open contours, text;
  `--shapes N --op cut=3 --closed cut --texts T --within-board`), `diff A B`, `svg`, `gcode`,
  `tiles PREFIX`, `render FILE OUT.png`, `dryrun`.
- **`sc_tools.py`**: tool lookup; never dump the whole tool list.

## Workflow

1. **Look first.** For an existing file: `sc_verify.py doc FILE`; note layer names and
   indices, operations, the board size and what lies outside it. Write edits to a new file.
2. **Plan in millimetres** with y down: x, y is the top-left of a box. Work out sizes, gaps
   and the board before building; say which operation each part gets.
3. **Build or edit** with the route above. Put each part on its layer (with layers in a
   spec, every item names one). Text that must be cut is live text in a filled font
   (`weld: true` joins script letters); pen and engrave text uses "StencilCraft Single Line"
   (ASCII only). Text `size` is in points and `x, y` is the baseline: size and place text,
   logos and imports by their measured outline with the builder's `fit` / `align`
   (`{"fit": {"height_mm": 25}, "align": {"center_x": 130, "below": ["$logo", 10]}}`).
4. **Read back**: the builder's report or `sc_verify.py doc` (0 problems), the export
   counts (`paths_by_kind` per operation), `render` and look at the PNG, and for a cutter the
   dry run's `operations` (one row per layer with holder, force, passes and path count).
5. **Report** the files, the checks and their numbers, and the command the person runs to
   send it (for example `stencilcraft-cli cut --in F --model cameo-4 --media vinyl --device usb`).

## Traps that fail silently

- **Shape-adding commands sweep earlier shapes into the cut operation** (generate_*,
  text_add, shapes_offset, add-shape commands, also a template's guide circles). A score
  or pen line then sits in two operations and would be cut through. The scripts repair it
  (`repaired shape N` in the log) and `sc_verify.py doc` flags it; after raw MCP edits,
  run `doc` before exporting.
- **New shapes land on the top layer**, not on a layer of their operation. Move them with
  `shapes_move_to_layer` (index): they take that layer's operation.
- **A dry run without `layers` cuts every layer with the blade** at one force: name each
  score/draw layer (`--layer Fold:tool=2,force=10`, `Pen:skip`). Layer names, not kinds.
- **`kerf_apply` sets `apply_to_exports`**: every later export of that file (MCP and
  `run`) is offset by half the kerf, assuming the inside of each closed path is the part.
  `document.new` keeps the old kerf; the builder resets it to 0.
- **"above"/"below" and vertical arrays use y up**: `side: above` and `axis: vertical`
  place copies at larger y, which is *below* on the board, SVG and PNG.
- **After `shapes_make_compound` in a session, exports fail** ("member N is not a shape");
  save, reopen (`doc_open`), then export. The scripts always do this.
- **Kerf treats every closed shape as a part**: a hole drawn as its own circle grows by the
  kerf. Make holes part of the piece (`shapes_make_compound` of outline and holes) so they
  are inset; the builder reopens the file after a compound for you.
- **`tile-preview` draws every sheet upside down, rows in reverse**: check tiles with
  `sc_verify.py tiles` (count, sizes) and the tile SVGs themselves, not the preview.
- **G-code is y-down from the board's top-left**; a laser with its origin bottom-left
  burns it mirrored. Export with `"flip_y": true` (builder) for such machines.
- **Unknown params are refused as a whole** ("did not match any variant of untagged enum
  Command") and missing ones too: `shape.add-polygon` and `shape.add-star` need `rotation`;
  `shapes.transform` needs every field. Look up the fields in [commands.md](references/commands.md).
- **SVG text, fills and images are dropped on import** (a warning on stderr); convert text
  to paths first. `--fit-page` scales art to the board; without it the import is 1:1.

More, with fixes: [gotchas.md](references/gotchas.md).

## References

- [cli.md](references/cli.md): subcommands and flags, cutter models and media presets.
- [commands.md](references/commands.md): engine commands with their fields, MCP tools by task.
- [recipes.md](references/recipes.md): decal with weeding box, stencil with bridges, card
  with folds, tiled poster, sticker sheet, laser G-code, traced logo, cutter dry run.
- [gotchas.md](references/gotchas.md): every trap found while building this skill.
- [security.md](references/security.md): hardware sends, the app's control socket, files.
