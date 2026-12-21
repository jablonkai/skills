# Command ids by task (pinned to TextureCraft 0.7.4)

The registry holds 257 commands in 0.7.4 (251 in 0.7.0 to 0.7.3, 177 in 0.6.1; every id below is unchanged). These are the ones a headless texturing job needs. For
anything else, or when a pinned id fails after an update:

```sh
texturecraft-cli commands --filter mask     # id, label and the full param signature
texturecraft-cli commands --json            # the same as [{id, label, params, …}] (0.7.0)
```

`?` marks an optional param. `layer?` defaults to the selected layer, and `ts?` to the
active texture set. **Keys outside the signature are dropped silently**, so copy them
exactly (`tc_build.py` checks them).

## Texture sets

| Id | Params | Notes |
|---|---|---|
| `textureSet.list` | `{}` | |
| `textureSet.select` | `{ts}` | Takes an **integer index** only; a name is an error. |
| `textureSet.inspect` | `{ts?}` | Resolution, channels, layers count, baked, UDIM tiles. |
| `textureSet.resolution` | `{ts?, resolution, height?}` | 128–8192, a power of two; `height` (0.7.0) makes a non-square set. |
| `textureSet.channel.add` / `.remove` | `{ts?, channel}` | e.g. `emissive`, `opacity`. |
| `textureSet.settings` | `{ts?, description?, heightStrength?, normalMixing?, aoMixing?, heightToNormal?, uvPadding?, normalFormat?: openGl\|directX}` | `normalFormat` is project-wide; see [export.md](export.md). |
| `textureSet.parts` | `{ts?}` | Mesh part names, for `layer.set {geometryMask}`. |
| `textureSet.rename` / `.visible` | | |

## Layers (act on the active set)

| Id | Params |
|---|---|
| `layer.add.fill` | `{name?, color?, roughness?, metallic?}`. `color` is `[r,g,b]` **linear** 0–1 (0.5 exports as sRGB 188), or `"#rrggbb"` sRGB. Only the channels you give get a source. |
| `layer.add.paint` / `layer.add.group` | `{name?}` |
| `layer.add.image` | `{name, channel?: baseColor, projection?: uv\|triplanar\|planar, scale?}`, from an imported resource. |
| `layer.fill.set` | `{layer?, channel, color?\|value?\|procedural?: kind, scale?, seed?, contrast?, balance?, invert?, low?, high?\|image?}`. Sets one channel's source; `procedural` is a noise kind such as `noise`. |
| `layer.fill.projection` | `{layer?, projection: uv\|triplanar\|planar\|spherical\|cylindrical, scale?, rotation?}` |
| `layer.blend` | `{layer?, channel?: id\|all, mode?, opacity?: 0..1, enabled?}` |
| `layer.list` | `{ts?}`, top first. |
| `layer.rename` / `.visible` / `.remove` / `.duplicate` / `.move` / `.group` | `{layer?, …}`. `layer` takes an id or a name. |
| `layer.instantiateAll` | `{layer?, copy?: bool}`. Puts the layer on top of every other set: linked instances, or independent copies with `copy: true`. |
| `layer.set` | `{layer?, heightMask?, geometryMask?: [part names]}` |
| `layer.fill.material` | `{layer?, material: built-in material id \| null}` (0.7.0): sets every channel a material writes on a plain fill. |
| `layer.blending.set` | `{layer?, channels: {id: {mode?, opacity?}}}` (0.7.0): several channels in one undo step. |
| `layer.add.decal` | `{image, channel?, x?, y? \| position?, normal?, …}` (0.7.0): a projected decal from an imported resource. |

## Masks and effects

| Id | Params |
|---|---|
| `mask.add.black` / `mask.add.white` | `{layer?}`. A black mask hides the layer until effects reveal it. |
| `mask.add.colorSelection` | `{layer?, color?: [r,g,b] ID colour, tolerance?}`, using the baked `id` map. |
| `mask.smart.list` / `mask.smart.apply` | `{name, layer?}` or `{path: .tcmask, layer?}`: `edge_wear edge_chipped dirt_cavities dust_top ground_dirt rust_leaks scratches grunge paint_chips fingerprints edges_soft edges_sharp exposed thin_areas dust_cavities moss_top water_stains sun_faded`, and since 0.7.0 `snow_top moss_ground rust_cavities edge_scratches dirt_streaks occluded` (24). It replaces the layer's mask effects. |
| `mask.smart.create` | `{layer?, path: .tcmask, name?}` (0.7.0): saves a mask as a user smart mask. |
| `mask.add.bitmap` / `mask.add.heightCombination` | `{layer?, image \| alpha}` / `{layer?}` (0.7.0) |
| `mask.invert` / `.toggle` / `.clear` / `.remove` | `{layer?}` |
| `effect.add.generator` | `{layer?, name?, generator?: edgeWear\|dirt\|thinAreas\|curvature\|ambientOcclusion\|position\|direction, level?, softness?, noise?, invert?}`. Goes into the mask; **needs baked maps** ([bake.md](bake.md)). 0.7.0 adds kinds (`fiberGlassEdgeWear worldSpaceNormals 3dDistance 3dLinearGradient uvBorderDistance grayscaleConversion drippingRust uvRandomColor uvChecker`) and a second parameter model: `wearLevel`, `wearContrast`, `grungeAmount`, `aoMasking`, `edgesMasking`… (stored under `generator.wear`). `level`/`softness`/`noise` still work and keep the earlier model; see `commands --filter generator`. |
| `effect.add.fill` | `{layer?, target?: mask\|content, name?, value?\|procedural?, scale?, seed?}`. A procedural noise in the mask breaks up a generator. |
| `effect.add.levels` | `{layer?, target?, inLow?, inHigh?, gamma?, outLow?, outHigh?}` |
| `effect.add.filter` | `{layer?, target?, filter?: id from filter.list}`: blur, threshold, invert, hsl, gradientMap… |
| `effect.set` / `effect.remove` | `{effect: id, …}`. The effect id comes from the add result `{"effect": N}`. |
| `effect.add.compare` / `effect.add.anchor` / `effect.add.paint` | Compare masks, anchor points read by later fills and generators, paint effects (0.7.0). |

## Smart materials

| Id | Params |
|---|---|
| `material.list` | `{}`: 93 ids, such as `steel rust iron_rusted steel_painted_worn copper_patina wood_oak wood_weathered concrete_dirty plastic_scuffed leather_worn …` |
| `material.apply` | `{material: id or label, above?, inside?, below?, top?, index?}`. Adds a group to the active set (a one-layer material such as `steel` adds a plain fill instead, 0.7.4) and returns `{"layer": id}`. The selection then sits **inside** the group, so a following `layer.add.*` lands in it (0.7.0). |
| `material.save` / `material.load` | `.tcmat` files. `material.load {path, above?, inside?, below?, top?, index?}` also takes a MaterialCraft `.mcmat` or `.mcraft` (0.3.0; since 0.7.0 `.mcmat` must be version 3, and from 0.7.0 to 0.7.4 the cook fails on macOS, see [gotchas.md](gotchas.md#materialcraft)) and returns `{"layer": id}`: a fill layer linked to the graph, named after the material. |
| `material.link.set` | `{layer?, id, value, cook?: true}`: sets an exposed input of a linked MaterialCraft layer and re-cooks it. `value` is a number, a list, a bool, `"#rrggbb"` or `{t, v}`. |
| `material.link.preset` / `material.link.cook` | `{layer?, name, cook?}` / `{layer?}`. A cook uses the set's resolution and baked mesh maps, so bake first. |
| `material.link.saveSource` | `{layer?, path}`: writes the layer's `.mcmat`, `.mcraft` or `.sbs` source back out for MaterialCraft. |
| `material.link.map` / `material.link.resolution` | `{layer?, channel, output}` / `{layer?, relative \| fixed, cook?}` (0.7.0) |

## Bake, export, files

| Id | Params |
|---|---|
| `bake.settings` | `{ts?, resolution?, antialiasing?: 1\|2\|4\|8, dilation?, maps?: [ids], ao?: {rays?, maxDistance?, …}, useLowAsHigh?, maxFrontal?, maxRear?, averageNormals?, lowSuffix?, highSuffix?, …}`, plus (0.7.0) `model` (the full nested settings) and `patch` (nested fields to change, e.g. `{"cage": {"kind": "CustomFile"}}`). With only `ts` it returns `[{model, …}]`, the nested settings in snake_case. |
| `bake.run` | `{ts?: index\|[indices]\|"all"\|"selected", cpu?: true, …any bake.settings key except exactTargets}`, giving `{baked, tracer}`. Settings given here persist and reach the sets synced with `bake.sync`; only the requested sets bake. `bake.settings {exactTargets: true}` edits only the named sets. |
| `bake.log` / `bake.autoRebake` / `bake.sync` / `bake.copy` / `bake.tile.set` / `bake.cage.paint` / `bake.skew.*` | New in 0.7.0: per-map bake state, auto-rebake, shared or copied settings across sets, UDIM tile selection, a painted cage and skew correction. |
| `bake.highPoly.add` / `.remove` / `.list` | `{path}` / `{index?\|name?\|all?}` |
| `bake.cage.set` / `bake.cage.clear` | `{path}`, a mesh with the low poly's triangles. |
| `export.plan` | `{preset?, ts?, format?, bitDepth?, dithering?, size?, colorSpace?, maps?}`, giving `[{ts, map, file, tile, udimPattern, format, bitDepth, size, height, warnings, …}]`. |
| `export.preview` | `{map, side?, …export.plan params}` (0.7.0): a small pixel preview of one output map. |
| `export.presets` / `export.preset.get` / `.save` / `.remove` | `.save` writes a user preset (app config). Prefer passing a preset object inline. |
| `file.exportTextures` | `{dir, preset?, ts?: index\|[indexes]\|"all", format?, bitDepth?, dithering?, padding?: none\|dilation\|dilationDefault\|diffusion\|infinite, dilation?, size?, normalFormat?: openGl\|directX, maps?, colorSpace?, materialX?, usdAsset?, shaderParameters?}`, giving `{files, warnings}`. 0.7.0 adds per-map overrides (`maps`), colour spaces, PSD/WebP/BMP/HDR output, an OpenPBR `.mtlx` per set and a `.usd` asset beside the textures. |
| `file.exportMesh` | `{path, format?: obj\|glb\|usda\|usdc\|usdz, recomputeNormals?}`. A GLB embeds the textures; obj (since 0.7.0, with a `.mtl`), usda and usdc write them next to the file. |
| `file.new` / `project.new` | `{mesh, resolution?, name?, uvTiles?, rebuildUvs?, template?, importCameras?}` / `{mesh?: builtin, …}` |
| `file.save` / `file.saveAs` / `file.saveCopy` / `file.reimportMesh` | |
| `resource.import` | `{path}`: an image for `layer.add.image`, a stencil or a decal. |
| `camera.add` / `.list` / `.select` / `.remove` / `.rename`, `camera.set` | `camera.add {name?}` saves the current view; `render --camera NAME` looks through it. `camera.set {yaw?, pitch?, distance?, fov?, target?, ortho?}`. |
| `edit.undo` / `edit.redo` / `edit.history` | `{steps?}`, inside one `batch`. |

Painting (`tool.*`: `tool.select`, `tool.brush`, `tool.material`, `tool.strokeUv
{points: [[u,v]…]}`, `tool.stroke` in viewport pixels) works headless too, but fills with
masks are the reliable way to build a material from a spec.
