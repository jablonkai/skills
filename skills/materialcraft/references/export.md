# Export (0.5.0)

`export` cooks the graph at its full size and writes **one image file per output node**; an output fed by a `value_processor` (the `atomics`
template's `brightness_value`) is a number and writes no file (`mc_export.py` and `mc_render.py --seam` skip it). The
graph size is the map size (`new --size`, `graph.size`). `export --size PX` or `WxH` (0.5.0) rounds
each side down to a power of two (16-8192); the `mc_export.py` size check expects the graph size, so
use the raw CLI for this. `--preset NAME` exports a saved preset, `--input ID=IMG` feeds a graph image input.

```sh
python3 $S/mc_export.py IN.sbs maps/ --format png --depth 16 --pattern '$(graph)_$(identifier)'
materialcraft-cli export IN.sbs maps/ --format exr --depth 32 --set wear=0.8
```

## Formats and depths

| `--format` | depth actually written | notes |
|---|---|---|
| `png` (default) | 8, 16 | colour maps RGBA, grey maps grey |
| `exr` | 32 (float) | always 32-bit float RGB, whatever `--depth` says (grey maps too); tiled, RLE |
| `hdr` | 32 (RGBE) | |
| `jpg`, `bmp`, `tga`, `webp` | 8 | `--depth 16` writes 8-bit |

`tif` was dropped in 0.5.0 (`unknown format tif`, exit 1). A depth the format can't write is **ignored silently**. `mc_export.py` refuses such a depth
and checks each file's real depth (PNG IHDR, EXR channel pixel type).

## Profiles: plain maps and MaterialX (0.5.0)

```sh
materialcraft-cli export IN.sbs mx/ --profile materialx            # material.mtlx + content-hashed maps
materialcraft-cli export IN.sbs maps/ --profile maps --normal-format directx
```

A profile chooses its own format and file names (omit `--format`/`--pattern`): `maps` writes
`<identifier>.png`, `materialx` writes `material.mtlx` plus `<identifier>-<sha256>.png` (height as `.exr`).
Both print `maps [{identifier, usage, file, colorSpace, size}]` and `displacementScale`.
`--normal-format opengl|directx` declares the normal convention and needs a profile.
`--displacement-scale U` scales the signed MaterialX displacement (default 1). `mc_export.py`
does not wrap profiles; check the printed `maps` yourself.

## File names

`--pattern` default is `$(graph)_$(identifier)` → `Wood_planks_basecolor.png`. Tokens:

| token | value |
|---|---|
| `$(graph)` | graph name (`Wood_planks`) |
| `$(identifier)` | the output node's `identifier` (`basecolor`, `roughness`, …) |
| `$(usage)` | the output's usage in camelCase (`baseColor`, `ambientOcclusion`) |

Any other token (`$(name)`, `$(size)`, `$(format)`) is **not an error**: it becomes `_name_`
in the file name. Characters such as `|` are replaced by `_`. A pattern without
`$(identifier)` or `$(usage)` makes every output write the same file. `mc_export.py` rejects
unknown tokens and colliding names.

The identifiers come from the output nodes; rename one with
`graph.select` + `graph.node.param {"id": N, "param": "identifier", "value": "albedo"}`.

## Variants

`--set id=value` (repeatable) cooks with those exposed-input values for this export only.
Export each variant to its own folder — `export` overwrites files with the same name.

## `.mcmat` — portable material for TextureCraft

```sh
python3 $S/mc_export.py IN.sbs maps/ --mcmat oak.mcmat --set wear=0.3 --texturecraft-check
materialcraft-cli publish IN.sbs oak.mcmat --graph 0          # or run IN file.exportMaterial '{"path": "/abs/oak.mcmat"}'
materialcraft-cli info oak.mcmat                              # the published interface
materialcraft-cli cook oak.mcmat --size 64 --set wear=0.9     # cooks it, prints output means
```

0.5.0 writes **version 3**: a zip of `material.json` (just `{"version": 3}`) and `source.sbs`
(the graph with its reachable source dependencies). There are **no baked maps** any more; the
consumer cooks the source at the size it wants. `info OUT.mcmat` shows the interface: `outputs`,
`parameters` (with `value`), `presets`, `size`, `supportedSizes`.

- `file.exportMaterial` takes only `{path, graph?}`; 0.4.1's `size`, `values` and `inputs` keys
  are gone (and an unknown key is ignored silently). The published `value`s are the graph's
  current inputs, so set them in the same batch: `graph.exposed.set` steps, then
  `file.exportMaterial`. `mc_export.py --mcmat` does that with its `--set` values and leaves the
  input package untouched.
- `file.sendToTextureCraft {graph?}` writes the `.mcmat` straight into
  `~/Documents/TextureCraft/library`, where TextureCraft's shelf lists it. That writes into
  the user's library — do it only when asked.

### Opening it in TextureCraft: fails on macOS with TextureCraft 0.7.2 and 0.7.3

```sh
texturecraft-cli new builtin:sphere t.tcraft
texturecraft-cli run t.tcraft material.load '{"path": "/abs/oak.mcmat"}' -o t2.tcraft   # → {"layer": N}
texturecraft-cli run t2.tcraft layer.list            # a fill layer with fill.link.graph = the graph name
```

TextureCraft 0.7.2 and 0.7.3 (ba45386) read version 3 (0.7.0 already wanted 3 and refused 0.4.1's
version 2), but it cooks the material in a helper started as `/bin/bash -c 'ulimit -v N; ...'`,
and macOS refuses `ulimit -v`. `material.load` fails with `MaterialCraft cook failed (exit status: 1,
... bytes of RAM available within the configured cap): texturecraft-cook: line 0: ulimit: virtual memory:
cannot modify limit: Invalid argument`, inside or outside a sandbox, so `mc_export.py
--texturecraft-check` reports `"ok": false` with that error. The `.mcmat` itself checks out
(`info`, `cook`). No setting lifts the cap (TextureCraft `cook:false` and `--ram-percent 100` fail the same way). Re-tested with MaterialCraft 0.5.0 and
TextureCraft 0.7.3. History: 0.1.x files (version 1) loaded in TextureCraft up to 0.6.1; 0.4.1's
version 2 loaded in neither 0.6.1 (reads up to 1) nor 0.7.0 (expects 3).
Where it does load, the linked layer keeps the material live:
`material.link.set {id, value}`, `material.link.preset {name}`, `material.link.cook` and
`material.link.saveSource {path}` change and re-cook it inside TextureCraft (see the
`texturecraft` skill). `mc_export.py --texturecraft-check` runs the load into a temporary
project and confirms the linked layer.
