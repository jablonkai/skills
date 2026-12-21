# texturecraft-cli reference (0.7.4)

`texturecraft-cli` is a headless TextureCraft. It opens no window. It reads and writes
`.tcraft` projects (zip archives holding `project.json`, the mesh, baked maps, layer
pixels, and any high-poly and cage meshes). In 0.3.0 it installs to `~/.local/bin` (a link into
`~/.local/share/artcraft-cli/texturecraft/current/`); the app
is `/Applications/TextureCraft.app` (bundle id `ai.storyteller.texturecraft`). The vendor's
`docs/control-protocol.md` is **not** shipped in the app bundle, so `--help`, `commands`
and `info` are the ground truth.

## Inputs

`<input>` is any of:
- a `.tcraft` project;
- a mesh file: `.glb .gltf .fbx .dae .usd .usda .usdc .usdz .abc .obj .ply .stl`;
- `builtin:<id>`, one of `material_ball sphere cube rounded_cube cylinder torus plane
  crate udim_plane`. This works for `new`, `run`, `batch`'s `open`, `render` and, since
  0.3.0, `info` (a mesh report with the UV report).

Relative paths, including those inside command params such as `bake.highPoly.add {path}`,
resolve against the current directory.

## Subcommands

| Command | What it does | Notes |
|---|---|---|
| `--version` | `texturecraft-cli 0.7.4 (a9bcffc 2026-12-14)` | Subcommands and flags unchanged from 0.7.0 (re-checked on 0.7.4), except that 0.7.4 accepts `--automation-read-root`/`--automation-write-root` as aliases of `mcp`/`serve` `--read-root`/`--write-root`. |
| `info F` | JSON for a project or a mesh | See below. Mesh files get a UV report; projects get `uv: null`. |
| `commands [--filter T] [--json]` | One line per command: `id  label  {params}` | `--json` (0.7.0) gives `[{id, label, params, enabled, menu, shortcut}]`, `params` still the signature string. The filter matches the id and label. |
| `run IN ID [JSON] [-o OUT] [--in-place]` | Runs one command and prints its JSON result | **Without `-o` nothing is saved.** `-o` overwrites another file without asking; onto IN it is refused (exit 2) without `--in-place` (0.7.0). |
| `batch SCRIPT.json [--in-place]` | `{"open": IN, "steps": [{"id","params"}…], "save": OUT}`, or a bare list of steps (on an empty project) | Stops at the first failing step, saves nothing, exits 1. Prints `{completed, failed: {id,index,error}, results}`. A `save` equal to `open` needs `--in-place` (0.7.0). |
| `bake IN [-o OUT] [--resolution N] [--maps a,b] [--in-place]` | Bakes every texture set | Without `-o` it needs `--in-place` to save over IN (0.7.0; 0.6.1 saved in place silently). `--maps` takes mesh-map ids ([bake.md](bake.md)). |
| `export IN DIR [--preset P] [--format F] [--padding M] [--size N]` | Exports every set | The default preset is `Document channels + Normal + AO (No Alpha)`. It has no flag for the set or the normal convention: use `run IN file.exportTextures` or `tc_export.py`. |
| `render IN OUT.png [--size WxH] [--view 3d\|2d\|uv] [--camera NAME] [--yaw D] [--pitch D] [--samples N] [--bounces N] [--cpu]` | Viewport render, or path traced with `--samples` | The viewport needs a GPU or software adapter. `--samples` path traces on the GPU when it has compute shaders (0.3.0), else on the CPU; `--cpu` forces the CPU. `--camera` looks through a camera saved with `camera.add`. The 2D view (`uv` is the same view, 0.7.0) shows set 0 only. It prints `wrote X (WxH, adapter, s)` to stderr. |
| `new MESH\|builtin:ID OUT.tcraft [--resolution N] [--sample]` | New project | The default resolution is **2048 for a mesh file but 1024 for a built-in**, so pass `--resolution`. `--sample` bakes (mesh maps at up to 1024 px) and applies a smart material to every set. It overwrites OUT without asking. |
| `mcp [--headless] [--when-closed C] [--token T] [--read-root D] [--write-root D]` | MCP server on stdio: the open window, or a session without one | `--bridge PORT` is deprecated in 0.7.0. See [security.md](security.md). |
| `serve [--port P] [--read-root D] [--write-root D]` | JSON lines (`{"id","method","params"}`) on stdio, or on 127.0.0.1:P with a token | See [security.md](security.md). |

Global options (0.7.0, before or after the subcommand): `--no-prefs` (ignore the app's saved
settings), `--data-folder DIR`, `--threads N`, `--reserved-cores N`, `--ram-percent P`,
`--open-limit-gib G`, `--cache-budget-mib N|auto`, `--undo-steps N`, `--gpu-raytracing
true|false`.

Exit status: 0 on success, 1 when a command failed, 2 on a usage error (including a refused
in-place save); 128 + N when killed by signal N. Since 0.7.0 errors go to stderr as
`error: …`, with the command id in front for a command error, e.g. ``error: unknown command
`x` ``, ``error: `bake.run`: unknown mesh map "ao"``, ``error: `textureSet.select`: valid
`ts` index required``, ``error: `layer.rename`: no layer 999``.

Typical timings on an M1 Pro: `new builtin:crate` 0.1 s; a 1024² AO and curvature bake of
the crate's 3 sets plus a 4-layer stack 6 s (`bake.run` reports the GPU or CPU tracer per set); a 3-set glTF export at 2048² 2.5 s; a 768² viewport render 2–3 s; a
256² CPU path trace at 16 samples 1–3.5 s.

## `info` JSON

Project (`kind: "project"`):
- `project`: the project name, used as `$project` in export file names.
- `mesh`: `{source, materials, triangles, vertices}`. `source` is `builtin:crate`, or
  `mesh.glb` for an imported mesh, whose `$mesh` token then expands to `mesh`.
- `textureSets[]`: `{index, name, resolution, size, channels[{channel, format}], baked:
  {maps, resolution} | null, layers (count), parts, uvTiles, visible, active}`.
- `layers`: the **active** set's stack only, top first. Use `run P layer.list {"ts": N}` for
  another set.
- `bakeMeshes`: `{highPoly: [{name, parts, triangles}], cage: {…} | null, skew, paintMaps, paintedCage}`.
- `activeTextureSet`, `selectedLayer`, `camera`, `display`, `history`, `modified`. A saved
  project reopens with `activeTextureSet` 0, whatever was selected when it was saved.
- The normal format is not in `info`. It is `normal_format` in `project.json` inside the
  zip, which `tc_inspect.py` reads.

Mesh (`kind: "mesh"`): `textureSets` (names), `materials`, `triangles`, `vertices`, `uv:
{materials, triangles, vertices, overlapRatio, uvOutOfRange, zeroAreaUvTriangles,
uvsGenerated, warnings}`. `uvsGenerated: true` means the mesh had no UVs and TextureCraft
unwrapped it automatically; the warning names the number of charts.

## Layer JSON (`layer.list`)

`{id, name, kind: fill|paint|group, visible, channels: {ch: {mode, opacity}}, fill:
{projection, sources: {baseColor: {uniform: [r,g,b]} | {procedural, scale, seed, …}}},
mask: {background: black|white, enabled, effects: [{id, kind: Generator|Fill|Levels|…,
name, blend, opacity, generator: {type: EdgeWear|Dirt|…, level, softness, noise}}]},
children: [...]}`. Layer ids are unique across all sets. Smart materials arrive as a
`group` with `children`. A MaterialCraft material (`material.load` of a `.mcmat`) arrives
as a `fill` whose `fill.link` holds `{graph, package, size, params: [{id, default, min,
max, value: {t, v}}], presets, inputs}`.
