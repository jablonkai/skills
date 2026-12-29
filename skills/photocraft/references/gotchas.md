# Gotchas (verified on 0.25.0)

Each of these was hit while building the skill. Most fail silently, so a read-back is the
only way to notice them.

## Layer names vs ids

Many commands accept a layer **name** in place of the numeric id, but not all of them
handle it the same way:

| Behaviour with `"layer": "Name"` | Commands |
|---|---|
| Resolves, and errors on an unknown name | `layer.setProps`, `layer.select`, `layer.hideLayers`, `layer.translate`, `layer.layerStyle.*` |
| Resolves, and errors on an unknown name (0.22.0+; **before that it silently ignored the name and edited the active layer**, exit 0) | `type.edit` |
| Refuses names outright | `image.variables.define` ("a def needs `layer`") |

So always pass numeric ids:
- `photocraft-cli run`: `python3 scripts/pc_inspect.py ids FILE Title Badge` gives
  `{"Title": 6, "Badge": 8}`. These ids hold for that file on disk.
- `serve` / `pc_session.py`: write `"layer": "@layer:Title"`. The script resolves it from
  `doc.inspect` right before the step and fails on a missing or duplicate name.
- **Ids change after a save and re-open** (a PSD written with ids 6, 8, 10 reopens as
  6, 7, 8…). Look them up again after every open; never reuse ids from another file or
  an earlier session.

If you must work by name, `layer.select {"name": "Title"}` (0.10.0+; add `occurrence`
for a duplicate name) makes that layer active, so a following `type.edit` without
`layer` hits it. `type.edit` replies with the `layer` it edited; check it.

`layerComp.apply {"comp": "Unknown"}` fails with `no layer comp named …` (0.10.0+). Take
comp names from `info` first anyway.

## Layer comps override visibility edits

A comp records each layer's visibility, position and appearance (layer styles). Applying
it, which `file.export.layerCompsToFiles` does for every comp, **restores the recorded
state**. A layer you hid before exporting reappears in every comp that recorded it as
visible. Text content and pixels are not part of a comp, so text edits carry through.

To make a visibility change stick in the comps: for each comp, `layerComp.apply` it,
make the change, then `layerComp.update {"comp": name, "what": "visibility"}`.
Use `"what": "position"` or `"appearance"` for those kinds of change. See
[recipes.md](recipes.md#template-edit-and-layer-comps).

## Paths and roots

- `serve` rejects every file operation without `--automation-read-root` /
  `--automation-write-root`, and any path containing `..`, even an absolute one.
  `pc_session.py` and `pc_compose.py` set the roots and normalise paths.
- Under `serve`, commands that take raw paths are disabled ("uses ambient filesystem
  paths"). Use `doc.place`, `doc.replaceSmartObject`, `doc.exportLayers`,
  `doc.exportDataSets` and `doc.importDataSets`, or switch to `photocraft-cli run`, which
  is trusted local.
- The output's parent folder must exist (`mkdir -p` first). `doc.exportLayers` refuses
  to overwrite files.
- `run --out`, `convert <out>` and `batch --out` equal to the input are refused unless
  `--in-place` (`run` since 0.16.0, `convert` since 0.13.0). The engine's
  `file.saveACopy` likewise refuses the document's own file without `"overwrite": true`.

## Geometry

- **Bounds come in two shapes.** Command replies (`doc.place`, `type.create`,
  `type.edit`, `shape.create`) give `[x0, y0, x1, y1]`; `info` / `doc.inspect` give
  `[x, y, width, height]`.
- `type.create` `y` is the **baseline**, not the top. The text box's top sits roughly one
  cap height above it. Place text, read its bounds, then `layer.translate` to the target
  (`pc_compose.py` does this for `anchor`).
- `type.create` defaults to 12 pt Inter. Always pass `size` (and `font`/`color`). It
  ignores a misspelled key: `"sizee": 40` gives 12 pt text and exit 0 (0.25.0).
  `type.edit` does the same, so `"txt"` leaves the text as it was.
- `doc.place` defaults to `fit: true`: an image larger than the canvas is shrunk to fit.
  Pass `fit: false` with an explicit `scale` (percent of its pixel size) when the size
  matters. `center` positions the layer's centre.
- `layer.smartObjects.replaceContents` (and `serve`'s `doc.replaceSmartObject`) **fills the
  old frame since 0.25.0**: an image of another shape is stretched, with exit 0 (600×600 into a
  160×80 slot came out 160×80). `"fit": "contain"` or `"cover"` keeps its shape. 0.24.6 kept the
  old **scale** (a 1600 px replacement in a slot placed at 40% landed 640 px wide); `"fit":
  "none"` still does. Scripts that refit with `edit.transform` and a `quad` keep working.
- Fill layers report `bounds: null`. A fill created without a selection covers the
  canvas; one created from a selection draws its shape through the **mask**. To measure
  the shape, run `select.loadSelection {"channel": "mask", "layer": id}` and then read
  `selectionBounds` (`[x, y, w, h]`) from `doc.inspect`. `layer.translate` moves the fill
  together with its mask.
- Duplicate layer names make every name lookup ambiguous. Don't name a new layer
  "Background" or reuse an existing name; `pc_compose.py` warns when the result has
  duplicates.

## Values and scales

- `layer.setProps` `opacity` is 0..1; layer-style `opacity` is 0..100. Opacity is stored
  in 8 bits, so 0.35 reads back as 0.349.
- CLI `--quality` and `doc.save` `quality` are 1..100 (`doc.save` rejects anything
  else since 0.12.0). Engine `quality` params
  (`file.saveACopy`, `file.export.*`, droplets, `file.automate.batch`) are **0..12**.
- WebP written with a quality is lossy (VP8); without one it is lossless (VP8L).
  `scripts/pc_verify.py files DIR --webp lossy` checks which one you got.
- `type.edit {"text": …}` replaces the whole text and keeps the existing character
  styles (0.16.0+). Use `replace` or `runs` to restyle part of it.
- `file.export.dataSetsAsFiles` rejects colliding file names before writing anything;
  add `{index}` to `naming` when set names may repeat.
- `layer.hideLayers` toggles: it shows the layers if they are all hidden already. Use
  `layer.setProps {"visible": false}` for an idempotent hide.
- Data-set CSVs: since 0.25.0 the first column names the sets only with
  `"useFirstColumnForNames": true`, in `run` (`file.import.variableDataSets`) and `serve`
  (`doc.importDataSets`) alike. Without it the sets come out as "Data Set 1…" and the files as
  `Data Set 1.png…`, with exit 0. 0.24.6 went by the header instead: exactly `dataSet`.
- Layer-style defaults can change between releases: a drop shadow with no values is opacity 35,
  distance 3, size 7 in 0.25.0 and was 75, 5, 5 in 0.24.6. Set them all for a stable look.
- A layer style set with `"enabled": false` (0.24.5) stays in `info`'s `effects.items`
  with `enabled: false` and doesn't render. Read the flag, not just the `kind`;
  `pc_verify.py --effect` checks only enabled effects.

## Process

- Running the app binary (`PhotoCraft.app/Contents/MacOS/PhotoCraft --help`) opens the
  GUI. Use `photocraft-cli <sub> --help` to read flags.
- `pc_live.py stop` (`app.quit`) discards unsaved edits without a prompt. Save first.
- A failing `run` exits 1 and writes nothing. A failing `batch` file is reported per
  file, and the others still run.
- The batch warning `lossy compression` is informational. WebP keeps the resolution
  since 0.16.0, so the old `resolution (DPI) not supported` warning is gone.
- `photocraft-cli batch` does not recurse into subfolders unless given `--recursive`
  (0.21.0), and then every result lands flat in `--out`, so same-named files overwrite
  each other: add `--naming '{serial}-{name}.{ext}'`. `file.automate.batch` with
  `"includeSubfolders": true` is flat too (on 0.25.0 a later same-named file silently
  replaces the earlier one); add `"namingComponents": [{"component":"name"},
  {"component":"extension"}]` to keep each result in its subfolder.
- Export presets (`file.export.presets.save`) live in the process that saved them: a
  later `photocraft-cli run` lists none. Save and use a preset within one `run` or one
  `serve` session.
