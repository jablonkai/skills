# Command registry (0.5.0, 137 commands)

Look up the live list rather than trusting this page after an update:

```sh
materialcraft-cli commands --filter exposed     # id, label, params signature
```

0.5.0 lists 137 ids (119 in 0.4.1). Every id this page and the scripts pin is still there; no
0.4.1 dump survives to name the exact additions. Signature changes that matter: `file.exportMaterial`
lost `size`, `values` and `inputs` (v3 `.mcmat`); `graph.node.base` takes `{param, value, inheritance}`
(the old keys still work as "legacy fields"); `file.export` gained `outputs`, `colorSpaces`,
`profile`, `preset`, `values`, `inputs`, `normalFormat`, `displacementScale` and lost `tif`.

Signatures: `key?` is optional; anything **not** in the signature is ignored without an
error. Commands marked ◆ refuse to run when nothing is selected (since 0.4.0 not `graph.node.param`, `.reset`, `.base`, `.bind`) — even with `id`/`ids` —
so run `graph.select {"ids": [N]}` first (the `id` given is then honoured).

## file

| id | params |
|---|---|
| `file.new` | `{name?, kind? (material\|function), template?, size?}` adds a graph to the package and opens it |
| `file.newPackage` | `{name?}` replaces the session with an empty package |
| `file.open` / `file.save` / `file.saveAs` | `{path}` / `{path?}` / `{path}` |
| `file.export` | `{dir, format? (png\|jpg\|tga\|bmp\|webp\|exr\|hdr), pattern?, depth?, size? (px or [w, h], rounded down to powers of two), outputs? [identifier], colorSpaces? {identifier: srgb\|linear\|raw}, graph?, profile? (maps\|materialx), preset?, values? {input: value}, inputs? {identifier: image}, normalFormat?, displacementScale?}` — same as the `export` subcommand |
| `file.exportMaterial` | `{path, graph? (index or SBS path)}` → version 3 `.mcmat` (= `publish`). The published values are the graph's current inputs: `graph.exposed.set` first, in the same batch |
| `file.sendToTextureCraft` | `{graph?}` writes the `.mcmat` into `~/Documents/TextureCraft/library` (TextureCraft's shelf) |
| `file.importBitmap` / `file.importVector` | `{path, name?, folder?}` imports an image / SVG into Resources (no node; add one with `graph.resource.add`) |
| `file.saveCopyAs` / `file.saveAll` / `file.reload` | `{path}` / `{}` / `{discard?}` |
| `file.newAtomicSample` | `{}` opens the original graph made only of native primitives (same as `new atomics`) |
| `graph.templates` | `{}` the template ids for `file.new`: `empty`, `pbr`, `atomics` (0.1.2 also had bricks, wood, ...) |
| `material.info` / `material.cook` | `{graph?}` the published interface / `{graph?, size?, preset?, values?, inputs?}` cooks a variation and returns output sizes and means (= `cook --size`) |

## graph (package and graph level)

`graph.open {graph: index|name}`, `graph.rename {name, graph?}`, `graph.delete {graph?}`,
`graph.duplicate {graph?}`, `graph.size {width, height}` (rounded **up** to powers of two, 1–8192) or
`{log2: [w, h]}`, `graph.seed {seed}`, `graph.format {format: u8|u16|f16|f32}`,
`graph.cook {full?, graph?}`, `graph.attributes {label?, category?, description?, author?, authorUrl?, tags?, group?, userData?}`,
`graph.createFromSelection {name?, ids?}`, `graph.context {physicalSize?, pixelRatio?, tiling?}`,
`graph.properties`, `graph.instance.add {document, graph, at?}` / `graph.instance.reference {id}`
(instances of graphs from open packages), `graph.resource.add {resource, at?}`.

Packages and folders: `package.activate/close/closeAll`, `folder.create/rename/remove/attributes/properties`,
`explorer.copy/move/paste`.

Function and pattern graphs (new in 0.2.0): `graph.function.set {function, target: {kind:
graph|parameter|dynamic|pattern, node?, owner?, parameter?}}` replaces a function graph,
`graph.function.edit {target?, edit: {action: add|move|connect|value|output, ...}}` edits it step by
step (`add` needs `operation` and `at`), `graph.pattern.set {id, pattern}` / `graph.pattern.edit
{id, edit}` do the same for an FX-Map's pattern subgraph, `graph.node.value_input {id, name, type?,
remove?}` adds a named value input to a processor, `graph.node.edit {}` resolves the selected
FX-Map / processor to its inner graph.

Inputs and presets: `graph.exposed.add {id?, label?, group?, description?, default?, min?, max?, editor?, clamp?, step?, bind?: {node, param}}`,
`graph.exposed.prepare {bind, default?}` (the settings an add would use, no change),
`graph.exposed.set {id, value}`, `graph.exposed.delete {id}`, `graph.preset.save {name}`
(stores the current values), `graph.preset.apply {name}`, `graph.preset.delete {name}`,
`graph.input.bind {identifier, resource? | path?, linear?}` / `graph.input.unbind {identifier}`
(images on `input_color`/`input_grayscale` nodes, e.g. a baked mesh map).

## graph.node and wiring

| id | params |
|---|---|
| `graph.node.add` | `{def, at? [x,y], snapToGrid?, params? {id: value}, connectFrom? {node, port?}, label?}` → `{id}`. `connectFrom` wires into the **first** input. |
| `graph.connect` | `{from, fromPort? (default output), to, toPort? (default first compatible input), detach? {to, toPort}}` — replaces an existing wire into that input |
| `graph.disconnect` | `{to, toPort}` |
| ◆ `graph.node.param` | `{id?, param, value}` |
| ◆ `graph.node.reset` | `{id?, param?}` |
| ◆ `graph.node.base` | `{id?, param? (outputsize\|format\|pixelsize\|pixelratio\|tiling\|randomseed), value?, inheritance? (relativeToInput\|relativeToParent\|absolute)}`; legacy `{sizeMode?, size?, format?, seed?, tiling?}` still accepted |
| ◆ `graph.node.bind` | `{id?, param, base?, input}` (`input: null` unbinds; stored as a `get_*` parameter function) |
| `graph.node.info` / `graph.node.parameterInfo` | `{id}` / `{id?, param, base?}` text about a node / a parameter's type, driver and inheritance |
| ◆ `graph.node.function` | `{id?, param, base?, mode? (empty\|constant), value?, function? {nodes, output}, remove?}` |
| ◆ `graph.node.rename` / `graph.node.move` / `graph.node.disable` | `{id?, label}` / `{ids?, by?, to?}` / `{ids?, disabled?}` |
| `graph.select` | `{ids, add?}` |
| `graph.selectUpstream` / `graph.selectDownstream` | `{ids?}` |
| `graph.align` | `{mode, ids?}` |
| `graph.wire.delete` / `graph.wire.swap` | `{wires: [{to, toPort}, ...]}` deletes the wires feeding those inputs / swaps the sources of two or more |
| `graph.wire.insertDot` | `{to, toPort, at?}` splits the wire with a `dot` node |
| `graph.frame.*`, `graph.comment.*`, `graph.pin.*`, `graph.annotation.select` | layout annotations |

## edit, view, library, session

◆ `edit.delete {ids?}`, ◆ `edit.deleteRelink {ids?}` (joins what fed the first input to what
it fed), ◆ `edit.copy/cut/duplicate {ids?}`, `edit.paste {at?, clip?}`, `edit.undo`,
`edit.redo`, `edit.selectAll`, `edit.selectNone`, `edit.duplicateWithoutLinks`, `edit.pasteWithoutLinks`,
`edit.finish` (ends the current undo group).

`view.2d {node?, port?, tiled?, channel?, histogram?}`, `view.3d {scene?, tiling?, yaw?, pitch?,
distance?, environment?, …}`, `view.3d.loadMesh {path}`, `view.3d.reset`, `view.3d.assign
{channel, node?, port?}`, `view.3d.outputs {reset?}`, `view.3d.clear`, `view.previewSize
{size}` — these change the app's views; headless, use `render` instead.

`library.list {filter?, category?}` (= `nodes`), `library.tree {filter?, category?, canvas?}` /
`library.add {entry, at?}`, `library.functions` / `library.function.add`, `library.reload`, `library.cache.*`;
`session.inspect {graph?}` (= `info` for any graph), `session.environment`, `session.history`.
New view commands (`view.3d.saveRender`, `.exportGeometry`, `.viewpoint`, `.saveState` ...) act on the
app's view; headless, use `render`.
