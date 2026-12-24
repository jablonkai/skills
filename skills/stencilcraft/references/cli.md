# stencilcraft-cli 0.1.1

`stencilcraft-cli help` (or no arguments) prints the usage; `run --help` and `cut --help`
print their flags. Every `--in FILE` also opens Silhouette Studio `.studio`/`.studio3`.
Errors go to stderr with a non-zero exit.

## Subcommands

| Command | What it does |
|---|---|
| `make-starter --out F` | A 100 × 150 mm sample: two cut rectangles and an engrave line. |
| `run --in F --export OUT` | Export by extension: `.svg .svgz .dxf .gcode .pdf .png .jpg` (`--dpi N`, default 300). |
| `run … --command JSON` | Engine command(s) on the loaded file first (repeatable, in order), e.g. `'{"command":"shapes.replicate-fill","params":{"ids":[1],"gap_mm":2}}'`; each effect printed as a JSON line. Export to `.stencilcraft` to keep the result. |
| `run … --apply-kerf MM [--kerf-join miter\|round\|bevel] [--kerf-limit N]` | Offset the export by half the kerf (outer paths grow, holes shrink). |
| `run … --tile-sheet WxH --overlap MM --tile-prefix P [--tile-marks] [--tile-bounds page\|artwork]` | Tiles go to `P-00.svg`, `P-01.svg` …; the `--export` file is **not** written. Marks: registration brackets and overlap guides. Bounds (new in 0.1.1): `page` (default) tiles the board, `artwork` the visible shapes, also where they lie off the board. |
| `run … .gcode` | `--feed MM_PER_MIN --power S --engrave-power S --passes N --ramp --laser-mode dynamic\|constant`; `--preview` prints a per-operation summary. |
| `tile-preview --in F --sheet WxH --out PAGE.svg [--overlap --columns --scale --marks --bounds page\|artwork]` | Every sheet of the tiling framed on one page. |
| `import --in F --out DOC.stencilcraft [--into DOC] [--fit-page [WxH]] [--no-join] [--join-tolerance MM] [--dpi N]` | SVG/SVGZ, DXF, PDF, EPS/PS, AI become cut shapes; PNG/JPEG/BMP/GIF/TIFF/WebP are placed as an image. Board = the art's size (1:1) unless `--fit-page`. |
| `import-svg --in F.svg --out F.stencilcraft` | SVG only. |
| `trace --in IMAGE\|DOC --out DOC [--threshold PCT --despeckle PX --low-pass PX --high-pass PX --hue MIN:MAX --min-saturation PCT --smoothing PX --corner DEG --mode all\|outer\|detach --remove-background TOL --dpi N --engrave]` | Trace the placed image into closed cut contours; the image stays in the file. |
| `trace-image --in IMAGE --out F [--threshold 0..255]` | Quick dark-silhouette trace at 96 dpi, no image kept. |
| `print-cut --in F --out SHEET.svg` | Artwork plus three registration marks (12 mm margin) for a manual print-then-cut. Print at 100 %. |
| `cut --in F [--model ID] …` | Encode for a cutter: **dry run** transcript by default; `--out FILE` writes the byte stream. `--device` sends for real (never from this skill). |
| `machines [--json]` | The 40 catalogued machines with their limits. |
| `devices [--status]` | USB cutters (needs a usb build). |
| `mcp [--control PORT]` | MCP server on stdio (headless); with `--control` it drives the open app window. |

Image sizes: a raster is placed at `--dpi` (default 96), so a 400 px wide PNG is 105.8 mm.

## cut flags

`--model ID` (default `cameo-4-pro`), `--media NAME|ID` (preset prefix: `vinyl`, `cardstock`,
`102` …; `custom` with `--force/--speed`), `--force N`, `--speed N`, `--tool` (autoblade,
ratchet, deep-cut, kraft, rotary, punch, pen…), `--holder 1|2`, `--depth 0..10`,
`--passes 1..10`, `--overcut MM (0..2)`, `--closed-overcut MM (0..5)`,
`--order none|speed|roller`, `--no-interior-first`, `--mirror` (HTV), `--weld`,
`--layer NAME:SET` (repeatable; NAME a layer name or `#rrggbb`; SET `skip` or
`tool=1|2,passes=N,force=N,speed=N`), `--mat none|12x12|12x24|8x12|15x15|24x24|8.5x12`,
`--media-size WxL`, `--regmarks W,L,X,Y` (+ `--regmark-search`, `--regmark-quad`), `--pen`,
`--track-enhancing` (force ≥ 19), `--bbox` (cut a preview rectangle instead), `--out FILE`.

Values outside a model's limits are refused, never clamped
(`force 50 outside 1..=33 steps`). The header shows media, force, speed, mat, order and the
cut area; with `--layer` one line per layer (`layer Fold: holder 2 … 1 paths`).

Silhouette media presets (ID: name — force/speed): 102 Vinyl Sticker 10/5, 100/101 Card
27/10, 106 Film Labels 14/10, 111 Thick Media 27/10, 112 Thin Media 2/10, 113 Pen 18/10,
122 Cardstock 30/10, 128/129 Inkjet Photo Paper 20/10, 27/10, 130 Magnetic Sheet 30/3,
134 Sticker Sheet 20/10, 135 Tag 20/10, 300 Custom (full list: `cut --help`).

## Machines (`machines`)

Silhouette: `portrait`, `portrait-2`…`-4`, `cameo`, `cameo-2`…`cameo-5`, `cameo-4-plus`,
`cameo-4-pro`, `cameo-pro-mk2`, `cameo-5-plus`, `cameo-5-alpha(-plus)`, `curio(-2)`
(export only), `craft-robo-*`, `silhouette-sd-1/2`. Graphtec: `graphtec-ce6000-40/60/120`,
`graphtec-ce7000-40/60/130/160`, `graphtec-ce-lite-50`. Generic: `generic-gpgl`,
`generic-hpgl`, `generic-dmpl`, `grbl-laser`. Cricut rows (`cricut-joy`, `cricut-maker-3` …)
are catalogued for mats and limits; `machine_capabilities {model}` shows whether one is
supported. Mat layout (`production_mats`) uses its own profile ids: `cricut-maker`
(default), `cricut-explore`, `cricut-joy`, `cricut-joy-xtra`, `cricut-venture`,
`silhouette-cameo`, `silhouette-cameo-plus`, `silhouette-cameo-pro`, `silhouette-portrait`.

## MCP

`stencilcraft-cli mcp` speaks newline-delimited JSON-RPC 2.0 (protocol `2025-03-26`):
`initialize`, `tools/list`, `tools/call`. Results are JSON in a text block; a refused call
has `isError: true` and changes nothing. One process = one document; paths are absolute
on this machine. `sclib.Session` in the scripts is a minimal client.
