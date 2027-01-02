# solidcraft-cli 0.81.0

Use the CLI inside the app (`/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli`).
A separately installed standalone copy (`~/.local/bin/solidcraft-cli`, a link into
`~/.local/share/artcraft-cli/solidcraft/current/`, itself a link to a version folder
such as `0.81.0/`; there is no `artcraft-cli` command on PATH) can be
older: it was once 0.22.1, with 461 commands instead of 493, and at the 0.58.0 check it
was still 0.57.0. At 0.59.0, 0.60.1, 0.60.2, 0.61.0, 0.62.0, 0.63.0, 0.64.0, 0.65.0, 0.66.0, 0.67.0, 0.68.0, 0.69.1, 0.70.0, 0.71.0, 0.72.0, 0.72.1, 0.73.0, 0.74.0, 0.75.0, 0.76.0, 0.77.0, 0.78.0, 0.79.0, 0.80.0 and 0.81.0 both copies match (same version, help text and
registry), and without the app the standalone copy works on its own. When they differ,
`sclib.cli()` warns and uses the app's copy.
The files differ: the app's `solidcraft-cli` is a small launcher that runs the app binary
as `SolidCraft --cli …` (the name `ps` shows), while the standalone copy is the whole CLI
and shows as `solidcraft-cli …`.
`/opt/homebrew/bin/solidcraft-cli`, when present, is a link to the app's copy. `sclib.cli()` picks
`SOLIDCRAFT_CLI`, then the app's copy, then PATH, and warns when PATH is older.

```sh
SC=/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli
$SC --version          # solidcraft-cli 0.81.0
$SC --help             # the full usage text below
```

Designs are `.sc` files since 0.79.0 (the help and the registry call them that). A
`.solidcraft` design from an earlier release opens as before, and `--save` or `file.save`
to a `.solidcraft` path still writes the same container, so either name works; the
scripts accept both.

## Script format

```json
{"commands": [
  {"command": "sketch.create", "params": {"plane": "XY", "name": "Outline"}},
  {"command": "sketch.rectangle.two_point", "params": {"p0": [0, 0], "p1": [60, 40]}},
  {"command": "sketch.finish", "params": {}},
  {"command": "solid.extrude", "params": {"distance": "thickness", "body_name": "Plate"}}
]}
```

`solidcraft-cli script design.solidcraft --out s.json` writes a design's history in this
format. `eval` and `run` replay it.

## Subcommands

| Command | What it does |
|---|---|
| `run SCRIPT [--in DESIGN] [--out F]… [--save F.sc] [--quiet] [--results] [--timings] [--profile] [--json-out F] [--allow-errors] [--param-check off\|warn\|strict] [--quality standard\|fine\|finest \| --chord MM] [--script-relative] [--validation each_step\|each_feature\|off] [--profile-out trace.json] [--param NAME=EXPR]… [--params-file F.json]` | Replays the script on a new design, or on `--in`. A failing feature exits 1 and writes nothing unless `--allow-errors` is given. `--out` exports by extension. `--quality` sets how closely an STL/OBJ/3MF `--out` follows curved faces (`fine` is about 3 to 4 times the size of `standard`, `finest` 8 to 18 times); `--chord MM` gives one chord tolerance in mm for every body instead and is refused together with `--quality`. `--script-relative` resolves file paths inside the script from the script's folder. `--param NAME=EXPR` (new in 0.47.0, repeatable) and `--params-file` (`{"NAME": "EXPR"}`, applied first) set existing parameters before the script runs, as `parameters.change` does; they need a design (positional or `--in`), and an unknown name fails the run. `--results` prints every step's reply, which is very large; prefer `--quiet` followed by `eval`. A script step that fails stops the run even with `--allow-errors`; `--results` then gives `{results, error: {step, command, error}}`. |
| `run --in F --out G…` | Converts with no script, for example STEP → STL/3MF. |
| `eval FILE [--json-out F] [--quiet] [--allow-errors] [--param NAME=EXPR]… [--params-file F.json]` (alias `inspect`) | Measures a design, part (STEP/STL/3MF/OBJ) or script and returns JSON. This is the read-back oracle. With `--param` it measures the design at those values and saves nothing (a misspelled name fails with `no parameter … in the design`). |
| `thumbnail DESIGN --out P.png` | New in 0.71.0: writes the 512×384 preview stored in the design at its last save. It draws nothing, so use `snapshot` for checks. |
| `eval SCRIPT --in DESIGN` | Runs the script on DESIGN, measures the result and saves nothing. Use it to preview an edit. |
| `script DESIGN [--out s.json]` | The feature history as a replayable script. |
| `textconv DESIGN` | New in 0.47.0: prints a design (or `.scdwg` drawing) as text for `git diff`: the container header, the document JSON, then a size and SHA-256 line per other file. Read-only. |
| `export-snapshot DESIGN --out snap.json [--param NAME=VALUE]… [--tolerance MM \| --relative-tolerance SHARE] [--body NAME]… [--suppress F<ID>]… [--edits edits.json] [--record]` | New in 0.53.0: the design evaluated at the given parameter values as one JSON file for analysis tools: `{schema, unit, design, parameters, materials, bodies, features, edits, failures}`, each body a welded mesh (`positions`, `faces`, `edges`, `vertices`) with `closed`, `size` and `shells`. It prints `snap.json: 1 bodies, 10 faces, 3902 triangles`, overwrites `--out` without asking, never touches the design, fails on an unknown parameter name and takes designs only (a STEP is refused). It gives no volume; `eval` stays the read-back. |
| `check DESIGN\|SCRIPT [--drawing ID\|NAME] [--sheet ID\|NAME] [--json-out F]` | Runs `drawing.check` on each drawing of the design and prints `{drawings: [{id, name, check}], findings}`. Exits 1 when anything is found; a design with no drawings gives `findings: 0`. |
| `snapshot SCRIPT\|DESIGN [--in F] --out shot.png [--width W --height H] [--view V \| --camera JSON] [--no-grid] [--no-axes] [--threads] [--transparent] [--labels bodies] [--body NAME:opacity=0.3,color=#rrggbb]… [--tool NAME]… [--section SPEC] [--quality coarse\|normal\|fine\|ultra] [--param NAME=EXPR]… [--params-file F.json]` | Headless viewport render, 1280×800 by default, on the GPU when `solidcraft-cli gpu` finds one, else on the CPU (the reply's `renderer` says which). `--transparent` gives an alpha background and takes about twice as long. `--quality` is the display meshing (default `normal`). `--param` and `--params-file` render the design at those values without touching the file, as in `eval`. `--threads` (new in 0.75.0) draws the marks of cosmetic threads, which are left out by default; they change too few pixels for `sc_verify.py png --differs`, so look at the picture. `--labels bodies` (new in 0.63.0) writes each body's name on the render and lists `labelled` (body, label, pixel), unlabelled and `hidden` bodies in the reply. |
| `render SCRIPT\|DESIGN --out img.png [--samples N] [--transparent] …` | Path-traced render. It is slow; use it for presentation images, not for checks. |
| `exec [--in DESIGN] [--save F] COMMAND [json]` | Runs one command on an empty headless design, or on `--in`; `--save` writes the resulting design. It refuses `--connect` (`exec doesn't take --connect`). |
| `commands [FILTER] [--schemas] \| --id ID` | The registry as JSON: id, label, `params` signature, `enabled`, `disabled_reason`. Unfiltered it is about 1.4 MB, so filter it (`FILTER` matches ids, in any case) or use `sc_commands.py`. `--schemas` adds each command's input and output JSON Schemas. `--id` prints one command's docs and schemas. |
| `mcp [--headless] [--in F] [--connect 127.0.0.1:PORT [--token T]] [--allow-path DIR]… [--allow-any-path] [--require-allow-path] [--param-check off\|warn\|strict] [--render-gpu] [--compact] [--structured] [--all-tools] [--step-mode] [--step-log FILE] [--http 127.0.0.1:PORT …]` | MCP server over stdio. See below. It runs until its stdin closes, so whoever starts it must stop it (the scripts do). `--render-gpu` is listed from 0.62.0 to 0.68.0 with no help text; the scripts do not pass it. The skill never passes `--allow-any-path`, nor `--http`, which serves the session on a loopback port behind a bearer token instead of stdio. `--structured` adds `structuredContent` to every tool result, for programs that call the tools. `--compact` (or `SOLIDCRAFT_MCP_COMPACT=1`) shortens tool output: `inspect_design` summarises sketches and takes `sketches`/`bodies` filters. `--step-mode` (new in 0.60.1, or `SOLIDCRAFT_MCP_STEP_MODE=1`) adds a `delta` (what each command did to the design) to `execute`, `call_command` and `batch` replies, unless a call passes `delta: false`; it is meant for local models and off by default, and the scripts do not pass it. `--step-log FILE` (new in 0.62.0, or `SOLIDCRAFT_MCP_STEP_LOG=FILE`) appends one JSON line per step that gets a delta (or is refused while one was asked) to a local file; the scripts do not pass it either. |
| `mcp setup [--dry-run] [--client …] [--live]` | Writes a `solidcraft` entry into AI-client configs. It changes the user's config files, so run it only when asked. |
| `skill [NAME [FILE]]` | SolidCraft's own agent guides, offline and with no MCP session: alone it lists the seven guides and their files, `skill solidcraft-modeling reference.md` prints one file. Same text as `sc_commands.py --doc`. |
| `crashes [list\|show ID\|replay ID]`, `gpu`, `licences`, `bench-*`, `oracle`, `kernel-cases`, `fuzz`, `recipe`, `icon`, `plugin check\|test\|precompile` (`precompile` new in 0.53.0) | Diagnostics, benchmarks and plugin packaging checks; not needed for normal work. |

`--view` takes `iso front back top bottom left right` or a view saved with `view.save`.
`--camera` takes `{target:[x,y,z], yaw, pitch, distance, fov?}` in mm and radians.
`--section` takes `z=27` (keeps the smaller side), `z=27,flip`, `XY`, `XZ` or `YZ`.
Two global flags work with any subcommand: `--max-file-size 2GB` reads STEP and design
files above the 512 MB / 256 MB defaults, and `--debug` logs to stderr. The 0.81.0 help (no new flags; the folder-limit flags of `mcp` are from 0.79.0; `compare` and `eval --fail-on-warnings` are from 0.78.0; `snapshot --threads` is from 0.75.0; with `snapshot --labels bodies`, new since 0.62.0) also
lists plugin-session flags (`--plugins-dir DIR`, `--keep-plugin-approvals`, `--plugin-limits F.json`) and
`render --legacy-memory-admission`; the skill uses none of them. `run --timings`
(with `--profile` for the kernel's share) prints per-step milliseconds for a slow script.
`run` and `eval --fail-on-import-warnings` (new in 0.68.0) exit 1 on any STEP, mesh or point-cloud
input warning before anything is written, even with `--allow-errors`; a clean STEP exits 0.
Since 0.81.0 it also stops on a file that a step of the script imports (vendor notes, not exercised).
`--fail-on-missing-fonts` (new in 0.71.0, not exercised) does the same when a design's sketch text
uses a font this machine lacks, which otherwise only warns on stderr.
Since 0.80.0 a failed `run` names the files its own steps had already written (`file.save`,
`file.export`): they stay on disk although `--out` and `--save` wrote nothing.
`run --flat-faces compact --curved-faces chord` writes a lighter STL/OBJ/3MF (the plate: 539 against
808 KB, same volume and closed); with no mesh `--out` either flag is refused.
`run --purpose distribution` (new in 0.73.0) writes an OpenUSD `--out` for viewers, such as a `.usdz`
for AR Quick Look on an iPhone: meshes only, Y up (the plate: 131 against 236 KB, and `eval` reads it
back closed). The default `interchange` keeps exact shapes beside the meshes, Z up. With no OpenUSD
`--out` the flag is refused.
`--tool NAME` draws that body solid and everything else see-through, which is useful to
show a cutter inside the stock.

## `eval` JSON (abridged)

```json
{"body_count": 1,
 "bodies": [{"name": "Plate", "closed": true, "volume_mm3": 23420.14, "mass_g": 30.21,
             "density_g_cm3": 1.29, "material": "Default", "area_mm2": 7135.15,
             "bbox": {"min": [0,0,0], "max": [60,40,10]}, "center_of_mass": [30,20,5],
             "faces": 14, "edges": 36, "vertices": 24, "measured_by": "smlib",
             "face_types": {"plane": 6, "cylinder": 8},
             "kernel": {"faces": 14, "edges": 36, "vertices": 24, "shells": 1}}],
 "params": [{"name": "thickness", "expression": "10 mm", "value": 10.0, "unit": "mm", "error": null}],
 "sketches": [{"name": "Outline", "profiles": 5, "dof": 14, "status": "solved"}],
 "timeline": [{"id": 2, "name": "Extrude1", "type": "ExtrudeFeature", "error": null, "warning": null,
               "suppressed": false, "rolled_back": false, "ms": 4.2}],
 "total": {"volume_mm3": 23420.14, "mass_g": 30.21, "area_mm2": 7135.15, "faces": 14,
           "edges": 36, "vertices": 24, "open_bodies_skipped": 0}}
```

- Volume and mass are given only for closed bodies; `open_bodies_skipped` counts the rest.
- Compare `faces`, not `kernel.faces`. `total` also sums area, faces, edges and
  vertices; each param carries `comment` and `model`, each timeline entry `ms` and
  `boolean_diagnostics`.
- `params` lists **user** parameters only. Sketch dimensions and feature inputs (`d1`…)
  come from `parameters.list {filter: "all"}`, which `sc_params.py --all` runs.
- A STEP file opens as one `BaseFeature`, with no history or parameters.
- The default density is 1.29 g/cm³. Mass only means something after `material.assign` or
  `body.mass`. With `body.mass`, `mass_g` is the given mass but `density_g_cm3` still shows the
  material's, so don't recompute one from the other.

## Formats

| Direction | Formats |
|---|---|
| Export (`--out`, `file.export`, MCP `export`) | `.step/.stp`, `.stl` (binary), `stla` (ASCII STL), `.obj`, `.3mf`, `3mf-tagged`, `.glb`, `.usd`, `.3dm`, `.urdf`, `.mjcf`, `.sdf` (a Gazebo model folder), `.json`. `.igs/.iges` by extension through `--out` and MCP `export` (IGES 5.3; `file.export`'s `format` help omits it, but `format: "iges"` works). `file.export` also takes `chord` (mm) in place of `quality`. STL/OBJ/3MF take `quality: standard\|fine\|finest`. `eval` reads STEP, IGES, glTF and USD back; it can't read its own `.3dm`. |
| Open (`--in`, MCP `open`) | `.sc`/`.solidcraft`, `.step/.stp`, packed STEP `.stpZ`/`.step.gz` (gzip; new in 0.75.0, read only), STEP XML assemblies `.stpx` with their part files in the same folder (new in 0.76.0, not exercised), `.igs`, `.3mf`, `.stl`, `.obj`, `.glb/.gltf`, `.usd`. A mesh opens as a mesh body (one `MeshFeature`), so `eval` measures it but B-rep features can't use it, and it exports to mesh formats only: STEP and IGES are refused (``STEP export writes solids and surfaces, and `NAME` is a mesh: convert it to a solid with Convert Mesh first, or export it as STL, OBJ or 3MF``). |
| Insert into the open design (`file.insert_step`, `file.insert_mesh`) | STEP, IGES, FreeCAD `.FCStd`, Rhino `.3dm`, meshes. |
| 2D | `sketch.export_dxf`, `sheet.export_dxf` (flat patterns), `file.export_view_dxf`. |

## MCP (what the scripts use)

`mcp --headless --param-check strict --allow-path DIR` gives a headless session in
which:
- **an unknown parameter key is an error** (``unknown key `bodyname`; did you mean
  `body_name`?``). Plain `run` drops unknown keys silently unless it is given
  `--param-check strict` too;
- file access is limited to the `--allow-path` folders, the open design's folder and a
  temp folder. Since 0.79.0 there is **no limit without `--allow-path`**; `--require-allow-path` refuses
  to start then (`needs at least one --allow-path DIR`), so pass both. `--allow-any-path` lifts the
  limit even beside `--allow-path`; don't use it;
- `tools/list` names only the core tools in 0.81.0 (`find_commands`, which takes `fields` since 0.76.0 to return only those, `call_command`,
  `batch`, `run_script` (new in 0.67.0, see below), `measure`, `inspect_design`, `body_topology`, `screenshot` (core since
  0.60.1), `conjure_mode` (new in 0.70.0), `skill_reference`, `pending`);
  every other tool still answers by name, which is how the scripts call them, and
  `--all-tools` (or `SOLIDCRAFT_MCP_ALL_TOOLS=1`) lists all 42 (36 in 0.69.1; new in 0.70.0:
  `conjure_mode`, `capture_views`, `cross_section`, `finalize_part`, `checkpoint`,
  `restore_checkpoint`);
- `conjure_mode` (or `mcp --conjure`, plus `--conjure-text-only` to leave out the
  per-step screenshots; both new in 0.70.0) switches the session to the vendor's Conjure
  mode: automatic step deltas, iso screenshots, rollback of invalid solids and its own
  tool set. The scripts don't use it;
- `describe_command` returns a short form since 0.70.0: a typed `input` signature with
  its `types`, plus `params`; pass `schemas: true` for the full input and output JSON
  Schemas (about three times the size; `sc_commands.py --id ID --schemas`). An unfiltered
  `list_commands` returns only ids; pass `compact: false` for the full list;
- tools include `batch` (all-or-nothing: on failure it reports `failed: {index, command,
  error}` with `rolled_back: true`, and `nothing was run` when the check before the
  first step caught it; `coalesce_edits: true`, new in 0.80.0 and not exercised, rebuilds once
  for a run of parameter and timeline edits), `execute`, `open`, `save`, `export`, `measure`,
  `inspect_design`, `set_parameter`, `screenshot`, `undo`/`redo`, `describe_command`,
  `list_commands`, `check_parameters`, `body_topology`, `compare_picture`, `new_design`,
  `version`, `crash_reports` and `skill_reference`;
- `running`, `pending` and `cancel` (new in 0.46.x) only matter when the server is
  bridged to the open app: a slow call there returns an error starting `still running:`
  without being cancelled. Don't resend it; `pending` waits for its result, `running`
  lists what the app is busy with, `cancel` stops it. Headless calls, which the scripts
  make, always run to their end; since 0.64.0 a headless `running` answers at once during
  a call and names it.

`run_script {source, dry_run?, …}` (new in 0.67.0) runs one TypeScript program in which each
command is a function: `solid.box({length: 80, width: 50, height: 6}, {expect: {bodies: 1,
volume_mm3: 24000}})`. It stops at the first wrong step, a failed `expect` included, names
its line and rolls the design back; `dry_run: true` measures and puts the design back after
a success too. Unknown keys are refused in a strict session. It runs for up to two minutes, or
`timeout_ms` up to 600000 (new in 0.75.0). `rollback_on_read_error: false` (new in 0.77.0, not
exercised) keeps the edits when a trailing step that only reads, such as `inspect.*`, fails. `steps` (new in 0.78.0, not exercised) can leave the steps that went well out of the reply. It is an MCP tool only, with no
CLI subcommand, and `sc_run.py` does not use it: prefer a command script there, whose
outputs are measured again. It helps in an MCP session when positions must be computed in a
loop, but numbers worked out in the program do not follow parameters. Guide:
`sc_commands.py --doc solidcraft-modeling/code-mode.md`.

`skill_reference {skill, file}` returns SolidCraft's own agent docs:
- `solidcraft-modeling` (`SKILL.md`, `reference.md`, `code-mode.md`): command shapes,
  sketch-plane axes, ids, a worked parametric plate, and `run_script` programs;
- `solidcraft-editing`;
- `solidcraft-checking` (`SKILL.md`, `reference/check-loop.md`, `reference/porting.md`):
  `check-loop.md` (new in 0.60.2) names the command that answers each kind of check (holes,
  walls, clearance, joint travel, stability, machinability);
- `solidcraft-mechanisms` (`SKILL.md`, `reference.md`): joints, motion;
- `solidcraft-sheetmetal` (`SKILL.md`, `reference.md`): `sheet.*` commands, bend
  arithmetic, rule values, a worked example;
- `solidcraft-conjure` (`SKILL.md`, `reference.md`): the vendor's Conjure mode, which the
  scripts don't use;
- `solidcraft-reporting` (`SKILL.md`, `reference/report-template.md`): turning a
  failure into a minimal bug report for the vendor.

`sc_commands.py --doc NAME[/FILE]` prints them.
