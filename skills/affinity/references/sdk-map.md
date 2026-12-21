# Affinity SDK map — curated digest of `sdk-docs/`

Distilled from the vendored SDK source (Affinity 3.3.0; updated for 3.3.4). Use this file to find the right
module and API shape *before* grepping `sdk-docs/`; grep only for exact signatures/params.
All modules load as `require('/name.js')` or `require('/name')` (vendored file `name.js`
mirrors the module).

**Debugging tip:** `const { inspect } = require('/inspect.js'); console.log(inspect(x));`
dumps any SDK object (handle objects, structs, enums) with all its getters — the fastest
way to discover what a node, fill or selection actually holds.

## The three ways to change a document

1. **`doc.<verb>(...)` convenience methods** — `Document` wraps nearly every command:
   `setBlendMode`, `setOpacity`, `setText`, `formatText`, `applyTransform`, `setShape`,
   `setLineWeight`, `setBrushFillDescriptor`, `deleteSelection`, `flatten`, … Most take
   `(args…, selection, [options], preview)`; pass `null` selection to use the current one.
   **Prefer these** — one call, one undo step.
2. **`DocumentCommand.create*(...)` + `doc.executeCommand(cmd, preview)`** — same verbs as
   statics (~400 in `commands.js`), needed when batching via
   `CompoundCommandBuilder.create()` → `addCommand(cmd)` → `createCommand()`.
3. **Node insertion** — single node: `doc.addNode(nodeDefinition, targetNode = null,
   childList = NodeChildType.Main, preview)` (returns nothing; inserts relative to the
   selection). Nested/positioned or several: `AddChildNodesCommandBuilder` +
   `setInsertionTarget(parent)`, then read the new node from `doc.selection` (see
   api-reference.md).

Everything is undoable: `doc.undo()/redo()`, `doc.history` (DocumentHistory),
snapshots (`doc.snapshots`, `DocumentCommand.createAddDocumentSnapshot`).

## document.js — Document (the hub)

- Lifecycle: `Document.current/.all/.load(path)`, `.createFromPreset(preset, landscape)`,
  `.create(options)` (verified; the new doc becomes current). Options default to **mm**;
  setters are write-only, so set units first:
  ```js
  const { UnitType } = require('/units.js');
  const o = NewDocumentOptions.createDefault();
  o.units = UnitType.Pixel; o.width = 1200; o.height = 800; o.dpi = 144;
  const doc = Document.create(o);
  ```
   `save()`, `saveAs(path)`, `close()` (**no prompt — discards unsaved changes**);
  `isDirty`, `title`, `path`.
- Structure: `rootNode`, `currentSpread`, `spreads`, `artboards`, `layers`, `pageCount`,
  `hasArtboards`; sizes `sizePixels/widthPixels/heightPixels`, `dpi`, `units`, `format`.
- Selection: `doc.selection` (Selection), `selectAll()`, `DocumentCommand.createSetSelection`.
- Export: `doc.export(path, FileExportOptions, FileExportArea, size)` —
  `FileExportOptions.createWithPresetName(name)` (names: `FileExportOptions.allPresetNames`);
  `FileExportArea.createForWholeDocument()/CurrentSpread()/Selection(sel)/Pages("1-3")`.
  Remember: script fs writes are Desktop-only.
- Spread/artboard mgmt: `addRectangularArtboard(rect, copyProps, copyGuides)`,
  `setSpreadSizeWithAnchor`, `setDocumentProperties`; switch spread with
  `DocumentCommand.createSetCurrentSpread(spreadNode)` (clears selection!).
- Guides: `addGuide(horizontal, pixels96)`, `moveGuide`, `removeGuide`.
- AI / photo ops (whole-doc verbs): `generateImage(prompt)`, `generativeEditImage(prompt)`,
  `removeBackground()`, `selectSubject()`, `detectDepth()`, `colourise()`,
  `imageTrace(edgeThreshold, curveFittingTolerance)` (bitmap → vector), macros
  (`importMacro/exportMacro/startRecordingMacro/…`).
- Raster selection: `rasterSelectAll/Deselect/InvertSelection`, `setRasterSelectionFromPolygon/
  FromObject`, `growShrink/feather/smooth/outlineRasterSelection`; also `flatten()`,
  `mergeVisible()`.
- Vector ops (3.3, all `(selection, preview)`): `boolOpUnion/Subtract/Intersect/Xor`,
  `divideShapes`; curves: `joinCurves(sel, isJoinStraight)`, `mergeCurves`, `breakCurves`,
  `separateCurves`, `reverseCurves`, `smoothCurves`. `boolOpUnion` verified: shapes →
  one `PolyCurveNode`.
- Raster ops (3.3): `rasterAutoLevels/Contrast/Colours/WhiteBalance(sel)`,
  `rasterFill(sel, mode, colour, opacity, blendMode)`, `rasterFloodFill(sel, point,
  tolerance, isContiguous, antialias, samplingSource, blendMode, colour)`,
  `rasterFloodSelect(point, …)`, tonal/colour selections `rasterSelectHighlights/
  Midtones/Shadows/Reds/Greens/Blues/Transparent/Opaque`, `rasterEdgeDetect` (+ H/V),
  `rasterPolarToRectangular` / reverse; layers `mergeDown()`, `mergeSelected()`,
  `flipCanvas(isHorizontal)`, `unlockAll()`; per-page props `setPageDocumentProperties`.
- Layer-effect setters: ~100 `set<Fx>LayerEffect*` methods (Bevel/Emboss, Outline, Inner/Outer
  Shadow & Glow, ColourOverlay, GradientOverlay, PhongBevel, GaussianBlur) — all take
  `(selection, …, enableIfDisabled, preview)`; `removeAllLayerEffects(selection)`. For the
  multi-instance effects (Outline, shadows, overlays) the instance `index` comes **after** the
  value since 3.3.3: `setOutlineLayerEffectRadius(sel, radius, index, …)`.

## nodes.js — node model (the ~300 KB one)

Hierarchy: `Node` → `LogicalNode` (fills/strokes) → `ContainerNode` (layers), `GroupNode`,
`DocumentNode`; `Node` → `PhysicalNode` → `SpreadNode`, `TextNode` (Art/Frame/Path/Table…),
`VectorNode` (`ShapeNode`, `PolyCurveNode`, `ImageNode`), `RasterNode` (pixel layers,
adjustments, live filters), `EmbeddedDocumentNode`.

- Type guards: `node.isShapeNode`, `.isTextNode`, `.isVectorNode`, `.isTextNodeDefinition`…
  are defined only on the classes they describe — elsewhere they are `undefined`, not
  `false`, so test truthiness (`filter(n => n.isShapeNode)`), never `=== false`.
- Traversal: `node.children` (lazy `Collection` — `filter/map/take/toArray/at(i)`, also
  iterable with `for…of`; `app.documents.all` by contrast is a plain Array); there is
  no descendants getter, so recurse through `children` for a deep walk. Also `nextSibling`,
  `spread`, `document`; reorder with `DocumentCommand.createMoveNodes(sel, target, moveType, childListType)`
  (the `moveTo*` node methods were removed in 3.3.4); `delete()`,
  `duplicate(transform?)`.
- Geometry: `spreadBaseBox`, `localVisibleBox`, `getExactSpreadVisibleBox()`,
  `transform` / `transformInterface`, `baseToSpreadTransform`.
- State: `isVisible`, `globalOpacity`, `blendMode`, `isLocked`/`lock()`, `description`,
  `tagColour`, `exportConfig`, `quickFX` (layer effects), `selfSelection` (1-node Selection).
- `LogicalNode`/`VectorNode` styling getters: `brushFillDescriptor`, `penFill`, `lineStyle`,
  `lineWeightPts`, `dashPattern`, `strokeAlignment`, `transparencyFill` — set via `doc.set*`.
- Adjustments (`*AdjustmentRasterNode`): BlackAndWhite, BrightnessContrast, ColourBalance,
  Curves, Exposure, HSLShift, Invert, Levels, Recolour, SelectiveColour, ShadowsHighlights,
  SplitToning, Threshold, Vibrance, WhiteBalance, ToneCompression/Stretch, Normals, Posterise.
  Live filters (`*FilterRasterNode`): Gaussian/Box/Median/Motion/Radial/Lens/Field/Max/Min
  blur, DepthOfField, Clarity, UnsharpMask, HighPass, Denoise, AddNoise, Bloom, Pixelate,
  Halftone, Ripple, Twirl, Spherical, PinchPunch, Vignette, Defringe, Voronoi, DustAndScratch…
  Pattern: `XxxRasterNodeDefinition.createDefault()` or `.create(params)` → add as child of
  the target node; tune later via `def/node.parameters` + `doc.executeCommand(
  DocumentCommand.createSetXxxParameters(selection, params))`.

## Creating specific node kinds

- **Shape**: `ShapeNodeDefinition.create(shape, rect, brushFill, lineFill, lineStyle,
  transparencyFill)` — recipe in api-reference.md.
- **Text**: build content first, then a definition from it:
  ```js
  const { StoryBuilder } = require('/storybuilder');
  const { ArtTextNodeDefinition, FrameTextNodeDefinition } = require('/nodes');
  const sb = StoryBuilder.create();
  sb.setToArtisticTextDefaultStyle(doc.dpi);        // or setToFrameTextDefaultStyle
  sb.addText('Hello'); sb.addParagraphBreak();
  sb.applyGlyphDelta(StoryDelta.createComposite([...]));   // pre-style the text
  doc.addNode(ArtTextNodeDefinition.createFromStoryBuilder({x: 100, y: 300}, sb));
  // FrameTextNodeDefinition.createFromStoryBuilder(frameRect, sb) for text frames
  ```
- **Image**: `ImageNodeDefinition.create(format)` + `.setBitmap(Bitmap.loadFromFile(path))`;
  pixel layer: `RasterNodeDefinition` + `.setBitmap(bm)`; mask layer (3.3.3):
  `MaskRasterNodeDefinition.create(bitmap)` → `builder.addMaskRasterNode(def)`.
- **Freeform path**: `PolyCurveNodeDefinition.create(curve, brushFill, lineStyle, lineFill,
  transparencyFill)` with a `PolyCurve` from geometry.
- **Measurement** (3.3): `MeasurementNodeDefinition` → `AddChildNodesCommandBuilder
  .addMeasurementNode(def)`; tune with `DocumentCommand.createSetMeasurement*` (units,
  precision, annotation offset, endpoint markers).
- **Layer/group**: `ContainerNodeDefinition.create(name)`; table: `TableTextNodeDefinition`
  (working example: `examples/tableFromJson.js`).

## Text stack (story*.js, glyphatts, paragraphatts, fonts)

- Read: `textNode.text` / `.getText(start, maxLen, format)`, `.story` (`.words` since 3.3.3),
  `.storyRange`, `.textFrameInterface` → `.textFlow` (3.3.3, `textflow.js`): `frameCount`,
  `hideOverflow`, `getOverflowInfo()`; hide overflow with
  `DocumentCommand.createSetTextFrameHideOverflow(sel, bool)`.
- Write: `doc.setText(text, selection)` replaces; `doc.formatText(delta, selection)` styles
  the *text selection* (or whole node selection).
- `StoryDelta` statics = every text attribute: `createFamilyName/Weight/Italic/Width`,
  `createFont`, `createAlignX(ParagraphAlignXType.Centre)`, `createBrushFill(fd)` (text
  colour), `createGlyphDouble(GlyphAttDoubleType.Height, px)` (font size — in **document
  pixels**: `pt * doc.dpi / 72`; the same unit as `GlyphAtts.height`), underline/caps/
  super-sub/leading/indent/hyphenation…, combined with `createComposite([...])`.
- `GlyphAtts.create()` / `ParagraphAtts.create()` — absolute attribute sets for StoryBuilder
  (`sb.setGlyphAtts`); deltas are usually easier.
- Fonts: `Font.create(family, weight, isItalic, width)`, `Font.all`, `FontFamily.all`,
  `FontWeight` = Thin, ExtraLight, Light, **Normal** (not "Regular"), Medium, SemiBold,
  Bold, ExtraBold, Black; document fonts: `doc.getFontNames()`.
- Glyph objects (fields, breaks, anchors, index marks): `glyphs.js`;
  `doc.insertGlyph(glyph, selection)`.

## Colour, fills, strokes (colours.js, fills.js, linestyle.js, hatch.js)

- `Colour.createRGBA8({r, g, b, alpha})` (0-255), also `createHSLAf/CMYKA8/LABA16/…`;
  convert via `colour.rgba8` etc. `SVG11.<name>` = all 147 named colours, `SVG11.random()`.
- `FillDescriptor.createSolid(solidFill, blendMode)` / `.create(fill, scaleWithObject,
  transform, blendMode, anchoredToSpread)`; fill types: `SolidFill.create(colour)`,
  `GradientFill.create(Gradient.create(stops), gradientFillType)`, `BitmapFill.create(bitmap,
  extendType, resamplerType, ignoreAlpha)`, `HatchFill`, `NoFill`; new in 3.3:
  `MeshFill.create(ColourMesh)` and `DiffusionFill.create(DiffusionCurveSet)` (working
  example: `examples/meshBubble.js`).
- `LineStyle.create(opts)` / `.createDefaultWithWeight(w)`; brush strokes via
  `lineStyle.pathBrush` (`PathBrush`, `pathbrush.js` — replaced 3.2's `vectorBrush` property); `LineStyleDescriptor.create(
  lineStyle, options)` adds arrowheads (`ArrowHead.create(style, opts)`), pressure,
  stroke alignment. Apply via `doc.setLineStyleDescriptor` or the per-prop setters.
- Gradients on canvas: `doc.setBrushFillDescriptor(fd, selection)`; blend modes:
  `BlendMode` enum (exported from several modules).

## geometry.js

`Point`, `Rectangle(x, y, w, h)`, `Size`, `Vector`, `Transform` (mutable, chainable:
`setIdentity().translate…` — prototype helpers over struct), `TransformBuilder`.
Curves: `Curve.createLine/Rectangle/Ellipse/Diamond/Lozenge`, `CurveBuilder`
(`addBezier`, `addArc`, `bulgeTo`, `versineTo`), `PolyCurve.create()` + `addCurve`,
`PolyPolyCurve` (hit-testing: `containsPoint`), `Polygon` (for raster selection),
`Spline` (for curves adjustments), helpers `rectsIntersect`, `unionRects`, `pointInRect`.

## Raster & pixels (rasterobject.js, pixelaccessor.js, rasterbrush.js)

- `Bitmap.create(w, h, RasterFormat.RGBA8)` / `Bitmap.loadFromFile(path)`; `PixelBuffer`
  exposes `.buffer` for byte access.
- `PixelReaderWriterRGBA8` (+ 16-bit/CMYK/LAB/mono variants) — direct pixel IO on raster
  nodes/bitmaps; working example `examples/bitmapWriter.js`.
- `doc.rasterSelection` (`RasterSelection`), brushes: `RasterBrush` (`VectorBrush` and
  `vectorbrush.js` are gone in 3.3.3 — vector strokes use `PathBrush`).
- `Bitmap.loadFromFile(path, format)` keeps the file's own format by default since 3.3.3
  (was RGBA8) — pass `RasterFormat.RGBA8` when pixel code expects it.

## Selections (selections.js)

`doc.selection` → `Selection` (`length`, `nodes`, `addNode(node)`); build one for any set of
nodes with `Selection.create(doc, nodesArray)` (verified) or `node.selfSelection`, then pass
it to `doc.set*` / `doc.boolOp*`. Sub-selections
(curve nodes/edges, fill mesh, table cells, text ranges): `CurveNodeSubSelection`,
`TableSubSelection`, `TextSelection`… — mostly consumed by curve-editing commands
(`createDeleteCurveNodes`, `createSetCurveNodeStyle`, knife/scissor cuts). 3.3.4: cut, split
and add-node take `(position, CurvePositionMode)` — `LengthFraction` (default), `Length`,
`Parameter` from `/geometry` — e.g. `createScissorCut(node, pci, ci, pos, mode)`,
`curve.cut(120, CurvePositionMode.Length)` to cut at an absolute length.

## UI, files, misc

- **dialog.js** — full declarative dialog API: `Dialog` + `DialogColumn/Group/TextBox/
  ComboBox/Switch/ColourPicker/FillEditor/UnitValueEditor/…` for user-facing scripts;
  quick prompts: `app.alert/confirm/prompt/chooseFile` (+ `*Async`).
- **fs.js** — `fs`/`File.readAll(path)`, `File.open`, `Directory`, `FileSystemPromises`
  (exists/copy/remove/createDirectories…). Sandbox: Desktop only (`app.userDesktopPath`).
- **network.js** — `HttpRequest` exists but script networking is normally disabled.
  3.3.3: `doAsync(callback)` is Node-style `(err, result)`; `HttpResponse.isSuccess`.
  3.3.4: read bodies with `getContentString(enc)` / `getContentBytes()` (Buffer),
  `contentSize`, `contentCharset`; `.content` is deprecated.
- **resource.js** (3.3.3) — `Environment.resources` → `ResourceBundle` of files bundled with a
  library script (no filesystem permission needed); `Bitmap.loadFromResource`,
  `File.createFromResource`.
- **locale.js** (3.3.3) — `Locale.current` (`id`, `isoCode`), `userPreferredLanguageIDs`.
- **timers.js** — `setTimeout/setInterval/setImmediate` (scripts can be async;
  console output only while script runs); 3.3.4 adds a blocking `sleep(ms)` (verified).
- **collection.js** — node `.children` (and most node-list getters) are lazy `Collection`s:
  `filter/map/some/reduce/take/toArray/at(i)`, iterable with `for…of`. Exception:
  `app.documents.all` is a plain JS Array (no `toArray`). When unsure, `[...x]` works on both.
- **buffer.js** — Node-like `Buffer` for pixel/file IO; `Buffer.alloc(n)`, `byteLength` (3.3.4).
- **common.js** (3.3.4) — `BlendMode`, `EnumerationResult`, `ErrorCode` (replaces
  `require('affinity:common')` in examples).
- **refcontrol.js** (3.3.4) — `RefControl.create()` → `ref/unref/hasRef/cancel/isCancelled`,
  a cancellation/keep-alive token.
- **environment.js** (3.3) — `Environment.permissions` (`{fileSystem, network, genAI}`),
  `.fileSystemRoots`, `.sdkVersionStr`, `.configuration`, `.getHeapStatistics()`.
- **os.js** (3.3) — `OS.platform/arch/osName/osVersion/Eol`.
- **logging.js** (3.3) — `LogFile.create(path, logLevel, append)` → `start/flush/stop`;
  captures console output to a (Desktop) file — see `examples/logToFile.js`.
- **inspect.js** (3.3) — `inspect(value, opts)`, `format(...)` (Node-style); see the tip at
  the top.
- **configuration.js** (3.3) — `ConfigurationItem.createFromJsonString(str)` — typed JSON
  tree the app uses for settings. 3.3.4 still loads the module but no longer serves its doc
  topic (listed, "File not found"), so it is not vendored; same for `ts/brushes.d.ts`.
- **exportconfig.js** — per-node export setup (`ExportConfig`/`ExportFormat`/`ExportScale`),
  applied with `DocumentCommand.createSetExportConfig(selection, cfg)`; for one-off exports
  prefer `doc.export`.
- **Interfaces** (`*interface.js`) — thin per-aspect views a node exposes (`baseBoxInterface`,
  `blendModeInterface`, `curvesInterface`, `pictureFrameInterface`, `storyInterface`,
  `artboardInterface`, `marginsInterface`…). Reach them from the node; rarely constructed.

## Gotchas found in the sources

- `Document` command wrappers execute immediately; the `DocumentCommand.create*` statics
  only *build* — nothing happens until `doc.executeCommand`.
- `preview: true` renders a preview without committing; clear with `doc.clearPreviews()`.
- Coordinate space for node definitions is spread coordinates (origin top-left of spread),
  in document units at `doc.dpi`.
- Almost every API has an `xxxAsync(…, callback)` twin plus `doc.promises` /
  `DocumentPromises` — stick to sync in scripts, it's simpler and output ordering is stable.
- `examples/*.js` wrap code in `function main()` + `module.exports.main` — live execution
  needs top-level code instead; the logic inside is still accurate.
- 3.3 renames: `ShapeRectangleCornerProxy` → `ShapeRectangleCorner`; `LineStyle.vectorBrush`
  → `.pathBrush`. Scripts or hints written for 3.2 may use the old names.
- 3.3.3 changes that break older scripts/hints: layer-effect `index` moved after the value
  (above); `createSetPen/TransparencyHatchFillAttributes(selection, attr, options)` (selection
  first now); `setBevelEmbossLayerEffectColour/Param` split into `…HighlightColour`,
  `…ShadowColour`, `…Azimuth/Depth/Elevation/Soften`; `Gradient.getStop(i)` returns a
  `ColourStop`; `QRPayloadVCard.getpPrefixes()` → `.prefixes`; `VectorBrush` removed.
  `tests/` is no longer shipped.
- 3.3.4 changes that break older scripts/hints: the `(isParametric, distance)` pair of
  `Curve.cut`, `createScissorCut`, `createSplitCurve` and `createAddCurveNode` became
  `(position, CurvePositionMode)`; `Node.moveTo*` removed (use `createMoveNodes`);
  `createSetShape` option `allowReplaceLikeShapes` → `onlyReplaceLikeShapes`;
  `doublePageStart`/`isDoublePageStart` → `isFullSpreadStart` (old names warn);
  `getSmall/LargeThumbnail()` take no arguments; `FillDescriptor.fillType` removed.
- 3.3.4 additions: `QRPayloadDataMerge` (QR code bound to a data-merge field, `shapes.js`);
  spread page-layout getters `isFacingPages`, `isFullSpreadStart`, `modelPageCount`,
  `spreadToModelPageOffset` (`nodes.js`); `Collection.at(-1)` takes negative indices.
- Enum classes expose `keys`/`values`/`entries` as **properties**; log
  `SomeEnum.keys` to discover valid values.
- Param bounds live in `param_ranges.min.json` / `struct_ranges.min.json` — check before
  guessing valid numeric ranges.

## File index (grep targets)

| Area | Files |
|---|---|
| App entry, documents | `application.js`, `document.js`, `documentproperties.js` |
| Node model, adjustments, filters | `nodes.js` |
| Commands, batching | `commands.js` |
| Shapes (30+ classes, QR payloads) | `shapes.js`, `shapeinterface.js` |
| Geometry, curves, transforms | `geometry.js`, `curvesinterface.js`, `drawingscale.js`, `units.js` |
| Colour, fills, strokes | `colours.js`, `fills.js`, `linestyle.js`, `linestyleinterface.js`, `hatch.js`, `brushfillinterface.js`, `pathbrush.js` |
| Text | `story.js`, `storybuilder.js`, `storydelta.js`, `storyinterface.js`, `glyphs.js`, `glyphatts.js`, `paragraphatts.js`, `fonts.js`, `textframeinterface.js`, `textflow.js`, `baselinegridinterface.js` |
| Raster, pixels, brushes | `rasterobject.js`, `rasterinterface.js`, `pixelaccessor.js`, `rasterbrush.js`, `rasterselection.js`, `buffer.js` |
| Layer effects | `layereffects.js`, `layereffectsinterface.js` |
| Selections | `selections.js`, `selectable.js` |
| Export | `exportconfig.js`, `exportableinterface.js` (+ `doc.export` in `document.js`) |
| Artboards, spreads, pages | `artboardinterface.js`, `artboardproperties.js`, `pageboxinterface.js`, `marginsinterface.js`, `physicalroot*.js` |
| UI dialogs | `dialog.js` |
| Files, network, timers | `fs.js`, `network.js`, `timers.js` |
| Runtime, permissions, debugging | `environment.js`, `os.js`, `logging.js`, `inspect.js`, `common.js`, `refcontrol.js`, `locale.js`, `resource.js` |
| Native API signatures | `ts/<module>.d.ts`, `ts/dom/<ApiName>.d.ts`, `ts/dom.d.ts`, `ts/handles.d.ts` |
| Node aspect interfaces | `baseboxinterface.js`, `blendmodeinterface.js`, `transforminterface.js`, `transparencyinterface.js`, `visibilityinterface.js`, `taginterface.js`, `descriptioninterface.js`, `editabilityinterface.js`, `imageresourceinterface.js`, `pictureframeinterface.js`, `compoundoperationinterface.js`, `exportableinterface.js` |
| Embedded documents | `nodes.js` (`EmbeddedDocumentNode`) |
| Valid ranges | `param_ranges.min.json`, `struct_ranges.min.json`, `struct_array_sizes.min.json` |
| Working examples | `examples/` — layout: artboardGrid, makeGrid, stepAndRepeat, alignToPage, cropMarks, addGuides, flexibleLayout; text: tableFromJson, splitStory, breakFrame, textOnCurvesAndShapes, boldItalics; curves: roundAnyCorner, cornerEffects, pathEffects, bulgedPolyline, divideLength, arrowheads; selection: selectObjects, swapObjects, randomise, countSelectedItems; pixels/fills: bitmapWriter, meshBubble; misc: logToFile, setDocumentFormat, adjustPageItems, opticalForward/Backward, strokesWeightUp/Down |
