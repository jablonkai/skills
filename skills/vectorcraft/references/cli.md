# vectorcraft-cli 0.27.0 reference

`vectorcraft-cli` is a universal binary in `~/.local/bin`. It renders headless, with no
window and no GPU. The app (`/Applications/VectorCraft.app`, bundle id
`ai.storyteller.vectorcraft`) is not needed for anything in this skill.

## Subcommands

### `run`: one-shot command chain

```sh
vectorcraft-cli run [--in FILE] [--cmd ID [--params JSON] | --commands FILE|-]... [--export FILE]... [--scale N] [--ppi N] [--width N] [--height N] [--background V]
```

- It opens FILE (any readable format) or starts with no document; give
  `--cmd file.new --params '{…}'` first in that case. It runs the commands in order,
  then exports each `--export` path in the format its extension picks.
- `--commands FILE` reads steps from a file, `--commands -` from stdin: a JSON array
  of `{"command": ID, "params": {…}}` (`"id"` works for `"command"`), or one such object
  per line (JSONL). Limits: 64 MiB, 100000 steps. It can sit between `--cmd` steps.
- `"$N.id"` in params refers to step N's result (0-based, counting every `--cmd` and
  `--commands` step), with `--cmd` and `--commands` alike. Errors name the
  step by the same number: `step 1 (nope.cmd): unknown command …`, exit 1.
  ```sh
  printf '%s\n' \
    '{"command":"file.new","params":{"width":200,"height":200,"units":"Pixels"}}' \
    '{"command":"text.create","params":{"text":"Hi","x":20,"y":100,"size":30}}' \
    '{"command":"object.setProps","params":{"id":"$1.id","name":"Greeting"}}' \
    | vectorcraft-cli run --commands - --export out.svg
  ```
  Refs only reach earlier results. Finding an object by name or text still needs a
  session (`vc_session.py`).
- It prints one JSON line per step: `{"step":"cmd", "command", "result"}` for a command,
  `{"step":"open"|"export", "path", "result"}` for `--in` and each `--export`.
- `--export` writes the first artboard for rasters and SVG, and every artboard for PDF.
  A `.ait` export is a template of every artboard. For another artboard use
  `--cmd document.export --params '{"path": "/abs/out.png", "artboard": 1, "scale": 2}'`.
- Without `--export`, nothing is written, so it works as a dry run of a command chain.
- `--scale`/`--ppi`/`--width`/`--height`/`--background` apply to raster exports as in
  `convert` (0.25.3).

### `convert`: one file to another format

```sh
vectorcraft-cli convert IN OUT [--scale N] [--ppi N] [--width N] [--height N] [--background V] [--artboard I | --range R] [--outline-text]
    [--decimals N] [--replace-lossy] [--editing-data] [--legacy-name-encoding ENC] [--preserve-editing] [--compress] [--ai-version 7|pdf]
    [--hidden-objects layer|omit|visible] [--transparent-images flatten|omit]
```

| Flag | Meaning |
|---|---|
| `--artboard I` | 0-based artboard (rasters, SVG, PDF) |
| `--range "1-3,5"` | 1-based artboards (PDF pages) |
| `--scale N` | raster scale: 2 → @2x pixels |
| `--ppi N` | raster pixels per inch (72 = 1x, 144 = @2x); wins over `--scale` (0.22.0) |
| `--width N` / `--height N` | raster file size in pixels, the other side in proportion; `--width` wins over `--height`, both win over `--ppi`/`--scale`; 0.01–64 px per pt (0.25.3) |
| `--background V` | raster background: `transparent`, `none`, `white`, `black` or `#rrggbb` (0.25.3); a PNG with a colour is written without alpha. Other formats ignore it silently |
| `--outline-text` | SVG: text as paths (no `<text>` left); `.ai` v7: type as outlines |
| `--decimals N` | SVG coordinate precision 1–7 (default 3) |
| `--replace-lossy` | allow OUT == IN even though reading IN dropped things — only with the user's consent |
| `--editing-data` | open a `.ai` (or an EPS with editing data) from its editing copy even when it draws differently from its PDF part |
| `--legacy-name-encoding ENC` | names in a `.ai`/EPS editing data that aren't UTF-8: `windows-1252` (default), `macintosh`, `windows-949`, `shift_jis`, `gbk`, `big5` |
| `--preserve-editing` | PDF: embed the native VectorCraft document as an attachment (default: omitted; the app's Save As PDF keeps it). The warnings say when it was written; it is left out for `--artboard`/`--range` without every artboard |
| `--compress` | write `.vectorcraft`/`.drawcraft` output gzipped; it reopens normally. Without it the file is plain text |
| `--ai-version 7` | legacy AI v7 output (one file per artboard, named after it: `OUT-<artboard name>.ai`; the result lists them in `files`) |
| `--hidden-objects layer\|omit\|visible` | AI v7 only: hidden objects go on a hidden layer above their layer (default), are dropped, or are written visible |
| `--transparent-images flatten\|omit` | AI v7 only: flatten transparent images with the art under them (default) or drop them |

The defaults:

- A PDF gets every artboard; EPS gets the bounds of the art; other formats get the first
  artboard.
- A `.ait` OUT is a template of every artboard, as `file.saveAsTemplate` writes it. It
  refuses `--artboard`/`--range`.
- Hidden layers and objects are kept (written hidden in SVG/PSD), as are live effects.

It prints `{"bytes", "format", "path", "warnings", "importWarnings"?}`. When IN is not
lossy, `convert IN IN` **silently overwrites** IN.

### `info`: the read-back oracle

`vectorcraft-cli info FILE` prints JSON:

- `artboards`: `[{name, rect: [x, y, w, h]}]` in points, whatever the document's units.
- `info`: title, `colorMode` (`rgb`/`cmyk`), `units`, `objects`, created and modified,
  and metadata.
- `kinds`: counts per kind, such as `Layer`, `Group`, `Path`, `Ellipse`, `Type` and
  `Symbol` (an instance). A star or polygon counts as `Path`, and so does SVG-imported
  art. When checking shapes, sum the shape kinds rather than expecting one name.
- `fonts`: `[{family, style, status: exact|substituted…, missing, missingGlyphs, objects}]`.
- `warnings`: the **import warnings**, meaning what didn't come in as it was (for
  example an EPS read from its preview, and why).

It has no layer tree, object names or text. Get those from a session (`find`,
`inspect`, `document.node`) or from `vc_verify.py doc --text/--has-text/--color`.

### `commands`

The whole catalogue as JSON: `[{id, label, menu, params, shortcut?, enabled, disabled_reason?}]`
(some entries also carry `ui`, `inputSchema`/`schema` or `host`).
`params` is a one-line signature with `→ {result}`. Query it with `vc_commands.py`.

### `mcp`: the session server

```sh
vectorcraft-cli mcp --headless --automation-read-root DIR --automation-write-root DIR
```

- It is an MCP server on stdio. `vclib.Session` speaks its JSON-RPC directly, so no MCP
  client configuration is needed.
- Once either flag is given, a root left out grants **no** access of that kind
  (`automation filesystem access is not granted: read authority is absent`). With
  **neither** flag the session is unconfined and reads and writes anywhere, so always
  pass both (the scripts do). Each flag may be repeated; a path inside any of its
  folders is allowed. Either flag implies `--headless`.
- Paths must be inside a root; anything else is refused (`automation path rejected:
  outside the write root`). Relative paths, in the file tools and in `command_run`
  params alike, resolve against the server's working directory; the scripts pass
  absolute paths so the result doesn't depend on it.
- A headless session starts with an untitled Letter document at index 0, so the first
  `file.new`/`open_file` returns `index: 1` (`run` starts empty, at 0).
- Without `--headless` it drives the open VectorCraft window when the person has let AI
  agents use it (Preferences › AI Integrations, or ArtCraft Launcher › Settings › AI
  agents when the suite's AI-MCP flag is on), else a windowless session;
  `--when-closed launch|headless|error` picks what happens while agents are allowed but
  the app is closed, and `--connect ADDR` is deprecated. Don't use either route: see
  [security.md](security.md).

Its tools, as used by the scripts:

| Tool | Use |
|---|---|
| `command_run {id, params}` / `command_batch {steps, atomic}` | any engine command; batch steps may be `draw_shape`/`draw_path` and use `"$N.id"` refs |
| `open_file {path, importer?, params?}` | opens as a new active document (several can be open; edits go to the active one) |
| `save_file {path, compress?, version?, preview?, precision?, options?}` | `.vectorcraft`, `.vctemplate`, `.pdf`, `.svg`, `.svgz`, `.ai` |
| `export {path, format?, artboard?, range?, scale?, outlineText?, options?, selection?}` | every writable format |
| `draw_shape` / `draw_path` / `add_text` / `set_paint` / `transform` / `pathfinder` / `apply_effect` | convenience tools with paint params |
| `doc_inspect {depth}` | artboards, layer tree (ids, names, kinds, bounds, fill/stroke), current layer, history |
| `render_preview {artboard, max_side}` | inline PNG (the scripts export a PNG file instead) |

Also there, unused by the scripts: `command_list`/`list_commands`, `run_command`,
`inspect_document`, `undo`, `redo`, `screenshot`, `create_graph`, `text_wrap`, and
`agent_folders` (the session's read and write roots, or `unrestricted: true` without
them). The session (34 tools in 0.27.0) also lists UI-driving tools (`inspect_ui`/`ui_inspect`,
`ui_screenshot`, `invoke_menu`, `open_panel`, `select_tool`, `pointer_gesture`,
`press_key`, `type_text`, `answer_dialog`); the skill never uses them.

### `thumbnail`

```sh
vectorcraft-cli thumbnail [--size N] IN OUT.png
```

A transparent PNG of the first artboard, N pixels on its longer side (1–1024, default
256). It is the quickest look at a file of any readable format; it fails on an input
over 256 MiB or a render over 20 seconds. A `.vectorcraft`/`.vctemplate` saved with a
preview (`save_file {preview: true}`) at least N pixels on its longer side is thumbnailed
from that preview without opening the document (0.27.0).

### `--safe-mode`

`vectorcraft-cli --safe-mode SUBCOMMAND …` runs any subcommand with no plug-in loaded
(0.25 added plug-ins: `plugin.*` commands, `open_file {importer}`,
`document.export {format: "plugin.<id>"}`). `mcp`/`run --allow-plugin-grants` lets a
session grant a plug-in its permissions with nobody approving; it can't be combined
with the automation roots, and this skill never passes it.

### `bench` / `perf`

These are render timing and performance budgets: diagnostics only, and never part of
a job.

## Formats

- **Readable:** .vectorcraft .drawcraft .svg .svgz .pdf .ai .ait .png .pns .jpg .jpeg .jfif .jfi .jif
  .gif .webp .tif .tiff .bmp .dib .rle .tga .vda .icb .vst .pcx .pxr .jpf .jpx .jp2 .j2k
  .j2c .jpc .heic .heif .psd .pdd .psb .jxl .vctemplate .dxf .emf .wmf .pct .pic .pict .plt .hpgl .hgl .hpg .eps .epsf .ps .af
  .afdesign .afpub .cdr .cdt .cmx .pcraft, and since 0.25.3 .jpe .cgm .dwg .dws .dwt
- **Writable:** .vectorcraft .svg .svgz .pdf .ai .png .jpg .gif .webp .tif .bmp
  .vctemplate .txt .dxf .eps .emf .wmf .plt .tga .psd .cmx .pct .dwg (0.25.3), plus `.ait` (an Illustrator template)
  from `run --export` and `convert`

Notes on specific formats:

- `.ai` output is PDF-compatible and reopens editable.
- `.vctemplate` opens as a new untitled document.
- WebP export is lossless only.
- SVG root `width`/`height` are written in the document's units (0.26.0): `mm`, `cm`,
  `in` or `pc`; pixel and point documents get bare numbers. The `viewBox` stays in
  points. Override with the `units` option (`px|pt|mm|cm|in`): top-level in
  `document.export`, inside `options` in the session's `export` tool. `convert` has no
  flag for it. Reopening such an SVG rounds the artboard by up to ~0.03 pt, which
  `vc_verify.py doc --size` tolerates.
- `document.export {format}` also takes `png8` (indexed PNG) and `tiff`.
- PDF and `.ai` output is reproducible when `SOURCE_DATE_EPOCH` is set, which helps
  when the outputs are hash-compared.
- `document.formats` (a command) lists each format's options.
- Raster pixel size = artboard size in points × `scale` (or × `ppi`/72). With neither,
  rasters use the document's **raster effects resolution**: 72 ppi (1 pt = 1 px) for a
  document made by `file.new` with a width and height, but 300 ppi for a print preset
  or a file saved that way (`file.new {"preset":"Letter"}` exports 2550x3300). Pass
  `--scale`/`--ppi`, or `--width`/`--height` for an exact pixel size (0.25.3), whenever
  the pixel size matters.
