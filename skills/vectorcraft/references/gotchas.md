# Gotchas (VectorCraft 0.27.0)

## Paint and geometry

- **The default new-art appearance is a white fill with a 1 pt black stroke.** Shapes
  from `shape.*`, `draw_shape` or `path.create` get it unless you set paint. Lines start
  with no fill.
  - Fix it with `"stroke": "none"` in `draw_shape`/`draw_path`, or
    `paint.setStroke {"none": true}` after a `shape.*` (new objects are selected).
  - `set_paint` also changes the default for the next art.
- **Coordinates are document points, y down.** The origin is the top-left of the first
  artboard.
  - `artboard.new` without `x` places the next artboard right of the last, with a
    20 pt gap.
  - `vc_build.py` lays artboards out with its own `spacing` and offsets object x/y by
    the artboard's position.
- **Text `y` is the baseline.** `size` defaults to the current character size (12 pt),
  so always set it. `justify: "center"` centres point type on `x`. For area type, pass
  `area: {width, height, fit: "autoHeight"}`.
- **Fonts:** a missing family is drawn in the fallback (Source Sans 3) without failing.
  `text.create` only adds a `warning` to its result (0.25.3), which `run` and
  `vc_build.py` don't stop on. `info.fonts[].status` is `exact` only when the font
  resolved (`missing` otherwise). Check it with `vc_verify.py doc --fonts-ok`, and name
  installed families. `Helvetica` (macOS) and `Source Sans 3` (bundled, the default)
  resolve.
- **Units:** `units` only sets the rulers. A bare number is points everywhere
  (`file.new {"width":210,"units":"Millimeters"}` is 210 pt wide); for another unit
  pass a string, `"210 mm"`. `info` and `inspect` report points too. The one place
  `units` leaks out is SVG export, whose root `width`/`height` use them (0.26.0):
  `{"width":210,"units":"Millimeters"}` gives `width="74.083mm"`. Use `units: "Pixels"`
  for web art, or export with `"options": {"units": "px"}`.
- **Raster size:** 1 pt = 1 px only at `scale: 1` / `ppi: 72`. With neither, a raster
  takes the document's raster effects resolution, which is 72 for a plain `file.new`
  but 300 for print presets and files saved with it (a Letter page exports
  2550x3300). Pass `scale` or `ppi` (or, in `run`/`convert` since 0.25.3, `--width`/
  `--height` for an exact pixel size), and check the exported pixel size.

## Ids and names

- Ids are integers per document. Imported files number layers and groups too, so ids
  can't be guessed. Use `find`/`inspect` or `@name:` refs.
- Ids survive save and reopen of a `.vectorcraft`. An SVG or AI re-import renumbers them.
- An untitled text object's **name is its content**: `find {"name": "ACME"}` stops
  matching once the text changes. Give text an explicit name (`object.setProps
  {"id", "name"}`; `vc_build.py` does this for `"name"`) when later steps need to find
  it.
- `document.find` `name`/`text` are **substring** matches. `vclib` prefers exact name
  matches, and an `@…:` ref fails when more than one object matches. Narrow the ref
  instead of guessing.
- Several documents can be open in a session, and commands act on the **active**
  (last opened or created) one. Use `document.activate {"index"}` to switch.

## Export and save

- PNG/JPG/SVG export the **first artboard** by default. PDF and `.ai` default to all
  artboards (`range`/`artboard` narrow them). EPS covers the art's bounds unless
  `useArtboards`.
- SVG text stays `<text>` unless `outlineText: true` (session export) or
  `--outline-text` (convert). PDF has its own switch, `options.advanced.outlineText`.
- `save_file` with a non-native extension changes the document's own path and format.
  `export` writes a copy and leaves the document as it was. Prefer `export` for
  deliverables, and `save` once for the `.vectorcraft`.
- `convert IN IN` and a plain `save` overwrite the source **without asking**. `convert`
  refuses (until `--replace-lossy`) only for an input it read in part, such as an EPS
  read from its preview. Having `importWarnings` is not enough: an SVG with scripts or
  missing linked images left out is overwritten, exit 0.
- EPS with `useArtboards: true` writes the combined file plus one per artboard
  (`a.eps`, `a_Artboard-1.eps`, …; see `files` in the result).
- Read the `warnings` of every export result. They name a font style drawn in another
  style, an image that couldn't be decoded, and EMF/WMF type or pattern fills written
  as outlines or tiles.
- PNG export leaves areas without art transparent. Since 0.25.3 `run`/`convert` take
  `--background white|black|#rrggbb`; in a session, add a background shape that fills
  the artboard if the user wants a solid one.
- WebP export is lossless only.

## Sessions

- File access fails closed:
  - A path outside the read or write root is rejected (`automation path rejected`).
  - A root left out grants nothing, but only when the other one is given: a session
    started with neither root is unconfined.
  - Relative paths resolve against the server's working directory, for the file tools
    and for engine commands' path params. The scripts absolutize `path`/`folder` keys
    so the result doesn't depend on it.
- `command_run` errors come back as `isError` with a message (unknown command, missing
  param). Most commands reject an unknown param (`invalid parameters … unknown parameter`), but some
  (`paint.setFill` next to a valid one) still ignore it silently, so check the signature with
  `vc_commands.py --id`. `convert` lists a flag its format doesn't read in `warnings`
  (`` `decimals` was not used: PDF files don't read it ``), so `vc_batch.py --to svg,pdf
  --decimals 2` reports that for each PDF; it is harmless.
- `command_batch` stops on the first error by default. Its `"$N.id"` refs only work
  inside that one batch, and the index must be digits (`"$0.ids[1]"`, never
  `"$0.ids[x]"`). `run` resolves the same refs across its steps.

## Imports

- `info.warnings` (in `convert`, `importWarnings`) lists what didn't come in: an EPS read
  from its preview, `.ai` editing data skipped in favour of the PDF part, unreadable
  hidden layers, or text drawn as outlines. Surface it to the user every time; it means
  the output can differ from the source.
- A `.ai` holds both a PDF part and editing data. By default VectorCraft reads the
  editing data only when it draws the same as the PDF part. `--editing-data` forces it.
- PDF import gives one artboard per page (`document.open {"pages": "2-3"}` for a
  subset).
