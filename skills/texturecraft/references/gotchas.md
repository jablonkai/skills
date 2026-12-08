# Gotchas (TextureCraft 0.7.2)

Each of these was reproduced against texturecraft-cli 0.7.2 unless marked fixed.

## Silent failures

- **Unknown param keys are dropped, and the command still succeeds.**
  `layer.add.fill {"colour": [1,0,0]}` adds a fill with *no* base colour source.
  `tc_build.py` refuses any key the registry signature doesn't name.
- **Colour values are not clamped.** `[255, 0, 0]` is stored as 255, which renders blown
  out. Use 0–1 floats or `"#rrggbb"`. Float lists are **linear** (`0.5` exports as sRGB
  188); a hex string is sRGB.
- **Generators on unbaked sets render as nothing.** An edge-wear mask on an unbaked crate
  exports with 0 % rust pixels; after an AO and curvature bake it is about 4 %. The same
  goes for smart materials, which use generators inside. `tc_build.py` checks the bake
  state before it runs.
- **Layer, mask and effect commands act on the active texture set only.** After
  `new builtin:crate`, the active set is `Crate`, so a stack built without selecting a set
  leaves `Lid` and `Handle` bare. The render shows it, but the CLI doesn't.
- **The glTF, Blender, Godot and OpenPBR presets ignore the project's DirectX setting.**
  `textureSet.settings {"normalFormat": "directX"}` doesn't change a glTF-preset normal
  map. Only the export's `normalFormat` does.
- **A loaded cage is not used until the bake is told to.** `bake.cage.set` stores the mesh,
  but the cage kind stays `DistanceBased`, and the normal map comes out byte-identical to a
  bake without the cage. Pass `"patch": {"cage": {"kind": "CustomFile"}}` to `bake.run`
  ([bake.md](bake.md)).
- **`material.apply` leaves the selection inside its new group**, so the next
  `layer.add.fill` in the same set becomes a child of the smart material. Put
  `material.apply` after the set's other layer steps, or `layer.move {layer, above: null}`
  the new layer out.
- **Importing a mesh imports no materials.** `baseColorFactor`, textures and
  roughness/metallic factors of a GLB are not turned into layers. Each set gets one empty
  paint layer, `Layer 1`.

## Saving and overwriting

- `run` without `-o` changes nothing on disk. A chain of `run` calls each starts from the
  file again, so use one `batch` (or `tc_build.py`).
- `new`, `run -o`, `batch` `save`, and `export` into a non-empty folder all overwrite
  another existing file without asking. The scripts refuse unless given `--overwrite`.
- Fixed in 0.7.0: `bake IN` with no `-o` no longer saves in place silently, and `run -o`
  or a batch `save` onto the opened project is refused; all three exit 2 unless given
  `--in-place`.
- A save (`-o`, batch `save`) does not create the output's parent folder: a missing one fails
  with `error: I/O error: No such file or directory (os error 2)`. `mkdir -p` it first.
- A failed batch step stops the batch, saves nothing and exits 1. The JSON names the step
  index and its error.

## Ids and names

- `textureSet.select` takes an integer index. `{"ts": "Lid"}` is an error.
  (`tc_build.py` maps set names to indices.)
- Mesh map ids are the camelCase ones (`ambientOcclusion`, not `ao` or `ambient_occlusion`; 0.3.2 renamed `normal_base` to `normal`, `world_space_normals` to `worldNormal`). Generator ids are camelCase
  (`edgeWear`, `thinAreas`). Smart material and smart mask ids are snake_case
  (`iron_rusted`, `edge_wear`). Preset names are full titles with parentheses.
- Layer ids are unique across all sets. The add commands return them as `{"layer": N}`,
  and effects as `{"effect": N}`.
- `info` lists only the active set's `layers`. Use `layer.list {"ts": N}` for the others.

## Reading back

- A project's `info` has `uv: null`. The UV report is in `info` of the mesh file or
  `builtin:<id>` (`overlapRatio`, `uvOutOfRange`, `zeroAreaUvTriangles`, `uvsGenerated`,
  `warnings`). `info builtin:<id>` failed with an I/O error in 0.2.0; it works in 0.3.0.
- A saved project reopens with texture set 0 active. `textureSet.select` lasts only for the
  rest of that `batch`; the selection isn't saved.
- The normal format isn't in `info`, and `textureSet.settings` returns `null`. Read
  `normal_format` from `project.json` in the zip (`tc_inspect.py` does).
- Export file names use `$mesh`, which is `mesh` for any imported file.
- TGA exports are RLE-compressed (image type 10 for colour, 11 for greyscale maps, still in 0.7.2), which Pillow can't decode
  ("buffer overrun", last seen in 0.6.1). Read them with ImageMagick (`magick in.tga out.png`)
  or `sips`.

## Resolution

- `new` defaults to 2048 for a mesh file but **1024 for a built-in** (`new builtin:crate`).
  Pass `--resolution` (or `"resolution"` in a `tc_build.py` spec, which defaults to 2048).
- Bake resolution defaults to 1024 regardless of texture resolution.

## Baking

- `bake.run` and `bake.settings` without `ts` act on the active set only. The `bake`
  subcommand bakes all of them.
- `--maps`/`maps` sets which maps are baked from then on. A later plain `bake.run` bakes
  only those maps.

## Rendering

- `render` needs a GPU or a software adapter. Without one, use `--cpu --samples 16`
  (`tc_render.py` falls back to that by itself).
- The default camera frames the whole mesh from the front-right (yaw ≈ 34°, pitch ≈ 14°).
  Use `--yaw 215` to see the back.
- The 2D view shows only the active texture set's UV square, and since a saved project
  reopens on set 0, `render --view 2d` shows set 0 only (0.3.0). A bare `Lid` or `Handle`
  shows only in the 3D view, so check every set there.
- `--samples` path traces on the GPU in 0.3.0 when it has compute shaders (about 6 s for
  256² at 8 samples on an M1 Pro); `--cpu` is faster for small previews (1–3.5 s for 256²
  at 16 samples in 0.7.0).

## MaterialCraft

- **TextureCraft 0.7.0 and 0.7.2 want `.mcmat` version 3.** MaterialCraft 0.4.1 wrote 2, and
  `material.load` of it fails with `unsupported: unsupported .mcmat version 2 (expected 3).
  Republish from the original authoring project`. materialcraft-cli 0.5.0 `publish` writes
  version 3, the first release that matches (0.6.1 read up to 1).
- **Every MaterialCraft cook fails on macOS in 0.7.0 and 0.7.2.** A version 3 `.mcmat` from
  materialcraft-cli 0.5.0 (and, in 0.7.0, a `.mcraft` from 0.4.1) gets past the version
  check, but the cook helper runs `ulimit -v`, which macOS rejects: `MaterialCraft
  cook failed (exit status: 1, …): texturecraft-cook: line 0: ulimit: virtual memory: cannot
  modify limit: Invalid argument`. `--ram-percent` and `--no-prefs` don't avoid it, nor does
  `cook: false` on `material.load`. The
  `material.link.*` commands cook too, so the MaterialCraft route is unusable headless
  until a fix.
