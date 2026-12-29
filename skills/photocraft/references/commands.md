# Engine commands most tasks need (pinned to 0.25.0)

The registry has 1133 commands (0.24.2 added `select.brush`, `edit.importProfile` and `file.scripts.loadMultipleDicomFiles`, which always errors; 0.24.3 added `paint.transformSymmetry`, `paint.symmetryHide` and `paint.symmetryLastUsed`, and `paint.setSymmetry` gained `radial`/`mandala` modes with `axes`; 0.24.4 added no ids; 0.24.5 added `layer.copyShapeAttributes`, `layer.pasteShapeAttributes` and `file.rawSaveImages`; 0.24.6 added none; 0.25.0 added 93 and removed none, see [New in 0.25.0](#new-in-0250), and every id in this file is present). This table pins the ids that were exercised for this
skill. For anything else, look it up instead of guessing an id:

```sh
python3 scripts/pc_inspect.py commands layerStyle          # every id containing the word, with params
python3 scripts/pc_inspect.py commands type create         # all words must match
python3 scripts/pc_inspect.py commands --exact image.imageSize
```

A guessed id fails with `unknown command`. A wrong param key is refused by most commands
(``unknown parameter `opacty` (expected: …)``), but `type.create` and `type.edit` ignore it
(0.25.0), so read the signature. `layer` params take a **numeric id** (see
[gotchas.md](gotchas.md#layer-names-vs-ids)). A trailing `?` marks an optional param; `=x`
is the default.

## Document and canvas

| Id | Key params |
|---|---|
| `file.new` | `width`, `height`, `mode` rgb\|gray\|cmyk\|lab, `depth` 8\|16\|32, `background` white\|black\|transparent\|#rrggbb, `resolution` |
| `image.imageSize` | `width`, `height` or `percent`, `resample` (bicubic, lanczos, preserveDetails…) → `{width,height}` |
| `file.automate.fitImage` | `width`, `height`, `dontEnlarge`: fit inside a box, aspect kept (**long-edge resize**) |
| `image.canvasSize` | `width`, `height`, `relative`, `anchor` topLeft…bottomRight, `extensionColor` |
| `image.crop` | `x`, `y`, `width`, `height`, `targetWidth/Height`, `contentAware` (fills the area a rotated or enlarged crop adds) |
| `image.trim` | `basedOn` transparent\|topLeft\|bottomRight |
| `image.imageRotation.90cw` / `.90ccw` / `.180` / `.flipCanvasHorizontal` | — |
| `image.mode.rgb` / `.grayscale`, `image.mode.bits8` / `.bits16` / `.bits32` | — |
| `layer.flattenImage` | — |
| `file.saveACopy` | `path`, `quality` 0..12, `layers` |

## Layers

| Id | Key params |
|---|---|
| `layer.new.layer` | `name`, `mode`, `opacity` |
| `layer.list` | `flat` → `{layers: [{id, name, kind, visible, bounds [x,y,w,h], selected, active}], activeLayer}` (top-down; the quickest id lookup inside a `run`) |
| `layer.new.group`, `layer.new.groupFromLayers` | `name`; the latter groups `layer` or, without it, the selected layers |
| `layer.setProps` | `layer` or `layers` [id…] (one step for all), `name` (one layer only), `visible`, `opacity` 0..1, `fill`, `blend` ("Multiply"…), `locked`, `clipped` |
| `layer.select` | `layer` id, or `name` + `occurrence` (for duplicate names), `mode` replace\|add\|toggle\|range\|remove |
| `layer.hideLayers` / `layer.showLayers` | `layer` (hideLayers **toggles** when every target is already hidden; prefer `setProps visible`) |
| `layer.duplicate`, `layer.delete`, `layer.mergeDown` | `layer` |
| `layer.moveTo` | `layer`\|`layers`, `target`, `position` above\|below\|into |
| `layer.arrange.bringToFront` / `.sendToBack` / `.bringForward` / `.sendBackward` | `layer` |
| `layer.translate` | `layer`, `dx`, `dy` |
| `edit.transform` | `layer`, `scaleX`/`scaleY` %, `rotate` deg, `dx`/`dy`, or `matrix`/`quad` |
| `layer.align.leftEdges` … `.bottomEdges`, `.horizontalCenters`, `.verticalCenters` | `to` auto\|layers\|selection\|canvas. `auto`: an active selection if any, else **one layer aligns to the canvas** (0.10.0+), several to their combined bounds |
| `layer.rasterize.layer` / `.type` / `.smartObject` | `layer` |
| `layer.exportAs` | `layer`, `path`, `scale` (CLI `run` only) |

## Content layers

| Id | Key params |
|---|---|
| `type.create` | `x`, `y` (**baseline** of point text), `text`, `box` [x,y,w,h] for paragraph text, `name`, `font`, `size` pt (**default 12**), `color` #rrggbb, `align` → `{layer, bounds [x0,y0,x1,y1]}` |
| `type.edit` | `layer`, `text` (replace all, styles kept), `replace {start,end,text}`, `runs` |
| `edit.findAndReplaceText` | `find`, `replace`, `action` changeAll, `allLayers`; with `allLayers` false, `layers` [id] limits it to those text layers (verified on 0.24.6); also `ignoreAccents`, `wholeWord`, `caseSensitive` |
| `layer.newFillLayer.solidColor` | `color`; fills the active selection, or the whole canvas when there is none |
| `layer.newFillLayer.gradient` | `from`, `to`, `angle`, `style` linear\|radial\|… |
| `shape.create` | `kind` rect\|roundedRect\|ellipse\|polygon\|star\|line, `rect` [x,y,w,h], `radii`, `fill`, stroke keys |
| `layer.copyShapeAttributes` / `layer.pasteShapeAttributes` | `layer` (0.24.5): copy one shape layer's fill and stroke, paste onto `layer` or every selected shape layer → `{layers}` (verified on 0.24.6) |
| `layer.newAdjustmentLayer.<kind>` | `curves`, `levels`, `brightnessContrast`, `hueSaturation`, `vibrance`, `colorBalance`, `blackWhite`, `photoFilter`, `exposure`, `gradientMap`, `colorLookup`, `selectiveColor`, `channelMixer`, `invert`, `posterize`, `threshold` |
| `file.placeEmbedded` / `file.placeLinked` | `path`, `scale`, `fit`, `center` (CLI `run` only; in serve use `doc.place`) |
| `layer.smartObjects.replaceContents` | `layer`, `path`, `fit` contents\|cover\|contain\|none (0.25.0; default `contents` stretches to the old frame) (CLI `run` only; in `serve` use `doc.replaceSmartObject`) |

## Selections and masks

| Id | Key params |
|---|---|
| `select.rect` | `x`, `y`, `width`, `height`, `ellipse`, `mode`, `feather` |
| `select.all`, `select.deselect`, `select.inverse` | — |
| `select.brush` (0.24.2) | `points` [[x,y],…] in document px, `size`, `hardness`, `opacity`, `mode` add\|subtract |
| `select.subject`, `select.sky`, `select.colorRange`, `select.magicWand` | see signature |
| `image.detectFaces` | `minScore` 0..1 → `{faces: [{score, rect [x,y,w,h], landmarks}]}`, best first (e.g. to crop around a face) |
| `layer.layerMask.revealAll` / `.hideAll` / `.revealSelection` / `.hideSelection` | `layer` |

## Layer styles

`layer.layerStyle.dropShadow` (`color`, `opacity` 0..100 = 35, `angle`, `distance` = 3, `spread`,
`size` = 7; up to 0.24.6 the defaults were 75, 5 and 5), `.stroke` (`size`, `position`, `color`), `.outerGlow`, `.innerShadow`,
`.innerGlow`, `.colorOverlay`, `.gradientOverlay`, `.patternOverlay`, `.bevelEmboss`,
`.satin`. Each takes `layer` (numeric id); without it they act on the selected layer(s).
`"enabled": false` (0.24.5) switches an effect off but keeps it: `info` lists it with
`enabled: false`, `pc_inspect.py` marks it `(off)` and `pc_verify.py --effect` doesn't count it.
`"add": true` stacks a second effect of the same kind. `layer.layerStyle.clear {layer}`
removes a style.

## Filters and pixel adjustments

These act on the active pixel layer. On a Smart Object they become smart filters.

`filter.sharpen.unsharpMask` (`amount` 1..500, `radius`, `threshold`),
`filter.sharpen.smartSharpen`, `filter.blur.gaussianBlur` (`radius`),
`filter.noise.reduceNoise`, and the rest of `filter.*`;
`image.adjustments.curves`, `.levels`, `.hueSaturation`, `.brightnessContrast`,
`.blackWhite`, `.desaturate`, `.invert`; `image.autoTone`, `image.autoContrast`,
`image.autoColor`.

## Layer comps, variables, export

| Id | Key params |
|---|---|
| `layerComp.new` | `name`, `visibility`, `position`, `appearance` (records the current state) |
| `layerComp.apply` | `comp` id\|name. an unknown name fails with `no layer comp named …` (0.10.0+); a typed `{"index": n}` (one-based, 0.20.1+) that is out of range does nothing and replies `unchanged: true` |
| `layerComp.update` | `comp` id\|name\|"*", `what` all\|visibility\|position\|appearance |
| `layerComp.list` | → `{comps, lastApplied}` |
| `file.export.layerCompsToFiles` | `dir`, `format` png\|png8\|png24\|jpg\|psd\|tiff\|tga\|bmp\|pdf (0.24.2; other formats the encoder writes, such as `gif`, work too, verified on 0.24.6; an unknown type errors and writes nothing), `prefix`, `comps` [id], `tiffLayers` (default true; false writes a flat TIFF), `index` (default true; false names files `<prefix>_<comp>.<ext>`, verified on 0.24.3). Files are named `<prefix>_NNNN_<comp>.<ext>`. `dir` must exist: a missing one fails with `Destination does not exist` and is not created (CLI `run` only) |
| `file.export.layersToFiles` | `dir`, `format`, `prefix`, `visibleOnly` (CLI `run` only; in serve use `doc.exportLayers`) |
| `image.variables.define` | `defs: [{name, layer: <numeric id>, type: textReplacement\|visibility\|pixelReplacement}]` (**names are refused here**) |
| `file.import.variableDataSets` | `path` (CSV), `delimiter`, `useFirstColumnForNames` (0.25.0, **default false**: without it the sets are `Data Set N`), `replace` (default true), `encoding`. Header = variable names |
| `image.variables.dataSets` | `dataSets: [{name, values: [{variable, kind, value}]}]`, `append` |
| `file.export.dataSetsAsFiles` | `dir`, `format`, `naming` "{name}" \| "{index}" \| "{document}", and in 0.24.5 "{number}" (one-based) \| "{paddedNumber}" (`{index}` came out as `002`, verified on 0.24.6); `start` is a zero-based first set. Colliding file names are rejected before anything is written |
| `file.export.presets.save` / `.get` / `.list` / `.delete` | `name`, `settings` {format, quality 1..100, scale, width, height, metadata…}. Not kept between `run` processes (see [gotchas.md](gotchas.md#process)) |

## New in 0.25.0

Exercised:
- `layer.newFilterLayer.<group>.<filter>` (blur, noise, sharpen, stylize, pixelate, other): a
  filter as a layer of its own, edited with `layer.setFilterLayer`. **Only `.pcraft` can hold it**: a
  PSD drops it with a warning on stderr and exit 0;
- `layer.newAdjustmentLayer.clarityDehaze`: a PSD turns it into a pixel layer, with a warning.
  Save `.pcraft` for both, and read the warnings.

Not exercised: `layer.newAdjustmentLayer.light` / `.grain` / `.rawDevelop`, `layer.setPosition`,
`layer.copySvg` (refuses a smart object), `layer.fillBehind`, `layer.convertToMockup`,
`layer.blendIntoScene`, `shape.roundCorners`, `slice.combine` / `.arrange`, `type.dynamicText.*`,
`type.characterStyle.load`, `brush.presets.exportAbr`, `gradient.presets.exportGrd`,
`document.before` / `.openBefore`, and `pdfStandard` (PDF/X) on `file.saveACopy`,
`file.automate.batch` and `file.export.layersToFiles`.

## Actions and automation

| Id | Key params |
|---|---|
| `actions.load` | `path` (.atn) → `{set, actions, steps, unsupported, warnings}` |
| `actions.newSet` | `name` → `{set}`; an empty set that `actions.record {"set"}` records into (new in 0.20.1) |
| `actions.play` | `action` name\|index; check `failed` in the result (the command itself still returns ok) |
| `file.automate.createDroplet` / `.runDroplet` | see [cli.md](cli.md#droplet) |
| `file.automate.batch` | `steps`, `input`, `includeSubfolders` (output is **flat**, a later same-named file wins; add `namingComponents` `[{"component":"name"},{"component":"extension"}]` to keep the tree under `output`), `naming`, `output`, `format`, `quality` 0..12 |
| `file.scripts.imageProcessor` | `input`, `includeSubfolders`, `output`, `format`, `quality` 0..12, `width`/`height` (fit, never enlarge), `convertToSrgb` |
| `actions.setColor` | `action`, `color` red\|orange\|…\|"" (Button Mode swatch) |
| `file.automate.contactSheetII`, `.photomerge`, `.mergeToHdrPro`, `.lensCorrection` | see signature |
