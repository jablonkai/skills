# figcraft-cli 0.21.0 reference

Verified on macOS with `figcraft-cli 0.21.0` (`~/.local/bin/figcraft-cli`);
`FigCraft.app 0.21.0` (`ai.storyteller.figcraft`) is installed alongside and not used. `figcraft-cli --help` is the vendor
reference; the `docs/cli.md` / `docs/mcp.md` it mentions are not shipped in the bundle.

## Contents
- [Subcommands](#subcommands)
- [File formats](#file-formats)
- [export in detail](#export-in-detail)
- [run in detail](#run-in-detail)
- [Common flags](#common-flags)

## Subcommands

| Command | What it does |
|---|---|
| `info FILE [--json]` | pages, top-level frames (id, name, type, size), node/style/variable/image counts, `notes` (import losses), `missingFonts` |
| `diff A B [--json]` | compares what two files hold, counted by kind (layers by type, fills, effects, auto layouts, style links, styles, variables, images, …); prints only the counts that differ, exit 1 when any does |
| `export FILE -o OUT [--format F] [--scale N] [--page NAME] [--node ID\|NAME] [--bleed L] [--crop-marks] [--bleed-marks] [--cmyk] [--output-intent] [--vd-compat bestEffort\|exact\|ignore] [--strict] [--layout flat\|flutter\|ios\|android]` | images, SVG, PDF, Android vector drawable XML, or the whole file as a `.fig` or Penpot 2.x `.penpot` copy; also `.jam` (boards only) and `.mp4`/`.webm` (Motion timeline) |
| `convert IN OUT [--strict] [--in-place] [--library LIB.figcraft]…` | any readable format to `.figcraft`, FigCraft `.json`, `.fig`, `.penpot`, `.svg`, `.pdf`, images (format from OUT's extension) |
| `render FILE -o OUT.png\|jpg\|webp [--scale N] [--page NAME]` | the whole page with its background, for a look |
| `run SCRIPT.json\|.jsonl [--in FILE] [--out FILE] [--strict] [--in-place]` | engine commands in a headless session; one JSON line per step |
| `commands [--json] [--filter TEXT]` | the command registry (use `scripts/fc_commands.py`) |
| `mcp [--headless] [--when-closed launch\|headless\|error] [--attach PORT [--timeout S]] [--automation-read-root DIR]… [--automation-write-root DIR]… [--automation-allow-server URL]…` | MCP server over stdio (use `scripts/fc_session.py`) |
| `plugin publish`, `connect publish`, `perf` | plugin upload, code-connect publishing, benchmarks — out of scope |

There is **no `describe` subcommand**: `commands --filter` / `fc_commands.py --id` show a
command's params. Exit status: 0 success, 1 a command failed, 2 usage error, 128 + N when
ended by signal N (130 for Ctrl-C).

`mcp` needs both root flags (exit 2 without them). Per its `--help`, calls go to the open
FigCraft window — started when closed — while the ArtCraft Launcher's AI agents switch
is on; `--headless` forces a session without a window, so `fclib.py` always passes it.
With the switch off (the state tested) both forms report `headless` and start no app.
New in 0.20.0: `--when-closed` picks what happens while the switch is on but the app is
closed, `--automation-allow-server URL` lets a confined session join or publish to that
server, and `--attach` is marked deprecated (plain `mcp` finds the open window instead).

## File formats

- **Read:** `.figcraft` (native), `.penpot` (Penpot 2.x; also a `convert` target), `.json` (FigCraft JSON or Figma REST-API file JSON,
  `GET /v1/files/:key`), `.fig`, `.sketch` (Sketch 48+) and `.xd` (Adobe XD, new in 0.20.0) (all best effort; `info` lists what wasn't imported), `.svg` (becomes vectors), raster images
  (an image layer), and camera raw files (`.dng`, `.cr3`, `.nef`, `.arw`, … developed as shot
  into an image layer).
- **REST JSON:** variables come from `<name>.variables.json` or `variables.json` next to the
  file (the session's `open_file` also takes `variables`). Unsupported node types are
  skipped and listed in `notes`, e.g. `WIDGET layers are not supported and were skipped`.
- **`.fig` write** (`export --format fig`, `convert x.figcraft x.fig`, `save_file x.fig`) is
  experimental: other apps may not open every file.
- **`.jam` write** takes boards only: a design file is refused (`only a board exports as
  .jam`, exit 1).
- **`.mp4` / `.webm` write** renders the page's Motion timeline (or `--node`'s part); a page
  with no animation is refused (`nothing on this page has an animation`, exit 1). The
  skill's scripts build no animations, so a real video export was not tested.
- **`convert --library LIB.figcraft`** relinks the frames a REST JSON import made of library
  instances. The library must have been published from the app; otherwise it exits 2
  (`has no published library`). A successful relink was not tested.
- **FigCraft JSON** (`convert x.figcraft x.json`) is a readable dump: `nodes` keyed by id
  with `type`, `name`, `parent`, `children`, `characters`, `component` (instances),
  `layout.mode`. Handy for diffing two versions.

## export in detail

- `-o DIR` (no image extension): **one file per top-level layer** of the page, named after
  the layer — main components on the page included.
- `-o FILE.png|jpg|webp|svg` without `--node`: one file of the **whole page**, all
  frames composited. `-o FILE.pdf` without `--node`: one PDF with **a page per top-level
  layer** (main components included — `scripts/fc_export.py --one-pdf` leaves them out).
- `--node ID|NAME`: one layer. With a duplicate name one match is picked silently; prefer
  ids (`info` or `fc_verify.py doc`).
- `--scale N` (raster, `2` or `2x`): 2 → exactly 2× the layer size (390×844 → 780×1688).
- `--page NAME`: another page; an unknown name fails and lists the pages.
- PDF print: `--bleed 3mm` (or `0.125in`, `9pt`, plain points) sets a BleedBox 8.5 pt
  outside the TrimBox (= the layer size in pt, 1 px = 1 pt); `--crop-marks` /
  `--bleed-marks` enlarge the MediaBox for the marks; `--cmyk` writes CMYK colour;
  `--output-intent` does too and embeds the conversion profile as the PDF output intent.
- SVG: text is outlined by default; the session's `export` takes `svgOutlineText: false`
  to keep `<text>`, and `svgIdAttribute: true` for layer names as ids.
- `--format xml` (or `-o x.xml`) writes an Android vector drawable (`<vector>`, `android:pathData`). Use
  `--node ID` for one layer; without it the whole page is composited. `--vd-compat bestEffort`
  (default) | `exact` | `ignore` sets how features a vector drawable can't express are handled.
- `--strict` (`fig`, `penpot`, `xml`; for `convert`/`run` also `.figcraft`, which holds everything): writes nothing and exits 1 when the format can't hold
  something, e.g. `x.xml wasn't written (--strict): … layer blurs were left out (S)`.
  Without it the same loss is a `note:` line and the file is written.
- `--layout flutter|ios|android` (new in 0.20.0; `OUT` is a folder): PNGs in app-project
  folders at the scales the platform wants — `name.png` + `2.0x/` + `3.0x/` (flutter),
  `name.imageset/` with `@2x`/`@3x` and `Contents.json` (ios), `drawable-mdpi/` …
  `drawable-xxxhdpi/` (android). Names are lowercased, and main components are exported
  too, as with a plain folder export. `flat` is the default.
- Existing outputs are **overwritten without warning**.

## run in detail

- The script is a JSON array (or JSON lines) of `{"command": id, "params": {...}}`.
- `{"$step": n}` anywhere in params is step n's result id (zero-based);
  `{"$step": n, "field": "…"}` picks another field. A string like `"$0.id"` is rejected.
- `command.batch {"commands": [...]}` groups steps into one undo step, with the same refs.
- The first failing step rolls the whole script back and exits 1; nothing is written.
- Without `--in` it starts from a new file; `--out` saves (format from extension).
  `--out` equal to `--in` is refused (exit 2) unless `--in-place` is given; the same
  holds for `convert IN IN`.
- Ids in a fresh document start at 2 (the page is 1), but don't hard-code them.

## Common flags

- `--no-system-fonts` (or `FIGCRAFT_NO_SYSTEM_FONTS=1`): only the built-in fonts (Inter,
  Lato, Liberation, Carlito, Caladea, Merriweather, BIZ UD …) — renders that match on every
  machine.
- `--automation-read-root DIR` / `--automation-write-root DIR`: confine one run; see
  [security.md](security.md).
