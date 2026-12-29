# photocraft-cli reference (0.25.0)

Verified against `photocraft-cli 0.25.0 (ce1b4ec66, 2026-12-28)`; it takes every flag listed here. Every subcommand prints
its own help with `photocraft-cli <sub> --help`; a flag the subcommand doesn't take is
an error. The CLI is the trusted local route: unlike `serve`, MCP and the desktop
control port, it may use ordinary filesystem paths.

## Contents
- [run](#run) · [info](#info) · [convert](#convert) · [batch](#batch) · [droplet](#droplet)
- [commands](#commands) · [serve](#serve) · [mcp](#mcp) · [perf-report](#perf-report) · [Formats and quality](#formats-and-quality)

## run

```sh
photocraft-cli run (<file> | --new '<file.new params>') \
  --cmd <id> [--params '<json>'] [--cmd <id> [--params …]]… \
  [--out <file> | --in-place] [--format <ext>] [--quality 1-100] [<format flags>]
```

The format flags, shared by `run`, `convert` and `batch`: `--tiff-layers`,
`--tiff-compression none|lzw|zip`, `--jpeg-format baseline|optimized|progressive`,
`--tga-bits 24|32`, `--dpx-bits 8|10|12|16`, `--dds-compression none|bc1|bc2|bc3`,
`--dds-mipmaps`.
Further flags in the help: `--metadata all|none|scrub` (flat exports embed the XMP packet
by default; `scrub` also drops EXIF and is refused for PSD/PSB/.pcraft output, verified on 0.25.0), `--tiff-transparency on|off`, `--tiff-pyramid`, `--no-maximize-compatibility`
(layered PSD without the merged image), `--pcraft-full-composite`, `--gpu`/`--no-gpu`,
`--approve-high-memory` (PSD/PSB imports), and for `convert` `--pdf-dpi`, `--pdf-pages`
and `--pdf-editable` (experimental). New in 0.25.0: `--no-system-fonts` (draw text with the bundled
fonts only, so a file renders the same on another computer) and `--scratch-dir DIR`. Apart from
`--metadata scrub` and `--no-system-fonts`, not exercised by this skill.

- Opens the file (or creates one with `file.new` params), runs the commands in order, and
  saves to `--out`. Each `--params` belongs to the `--cmd` before it.
- Prints one JSON line per command: `{"command": id, "result": …}`.
- **No `--out` = nothing is written.** The commands still run and report, so it works as a
  dry run.
- **`--out` equal to the input is refused** (0.16.0+: "is the input file, so the result
  would replace the original") unless `--in-place`. Write to a new path; use
  `--in-place` only when the user asked for an in-place edit.
- On the first failing command it prints `error: …`, exits 1 and writes no output.
- Commands that take a folder or file path (`file.export.layerCompsToFiles`,
  `file.export.layersToFiles`, `file.import.variableDataSets`,
  `file.export.dataSetsAsFiles`, `layer.smartObjects.replaceContents`,
  `file.automate.createDroplet`) work here with absolute paths. `serve` refuses them; it
  uses its scoped `doc.*` methods instead.
- One process per call: state (selection, active layer) does not carry over between
  calls, but the saved file does. Layer ids from `info` on the same file stay valid for
  `run` on that file.

## info

```sh
photocraft-cli info <file> [--compact] [--detail]
```

The document as JSON: `width`, `height`, `mode` (`Rgb`, `Gray`, …), `depth`,
`resolution`, `layers` (top first; groups nest under `children`), `layerComps`
(`[{id, name}]`), `variables` (`defs`, `dataSets`), `channels`, `selectedLayers`,
`activeLayer`. Each layer has `id`, `name`, `kind` (`Pixel`, `Type`, `Smart Object`,
`Fill`, `Adjustment`, `Group`, `Shape`, …), `visible`, `opacity` (0..1), `fill`,
`blend`, and `bounds` **as `[x, y, width, height]`** (`null` for a full-canvas fill).
Type layers add `text: {text, font, sizePt}`; layers with styles add
`effects: {enabled, items: [{kind: "Drop Shadow", enabled}]}`.

`--detail` adds every text and paragraph run, anti-aliasing and the full layer-effect
settings.

It reads flat images too (PNG/JPEG/WebP/TIFF/EXR), which makes it the cheapest way to
check output dimensions. `scripts/pc_inspect.py layers FILE` prints this as a tree.

## convert

```sh
photocraft-cli convert <in> <out> [--in-place] [--format <ext>] [--quality 1-100] [<format flags>]
```

The format comes from the extension (or `--format`). Layers survive only into
`.pcraft`, `.psd`/`.psb`, and `.tif` with `--tiff-layers`. Anything else is flattened,
with a warning on stderr. An `<out>` that is the input is refused unless `--in-place`.

## batch

```sh
photocraft-cli batch --actions <actions.json | set.atn> [--action <name>] \
  --in <dir> --out <dir> [--format <ext>] [--quality 1-100] [--in-place] [<format flags>]
```

- Applies one action list to every image in `--in`. Not recursive unless `--recursive`
  (0.21.0), which puts every result straight into `--out`, so same-named files in
  subfolders overwrite each other: add `--naming '{serial}-{name}.{ext}'` (tokens `{name}`,
  `{serial}`, `{date}`, `{ext}`; `--start-serial N`; a template without `{ext}` writes
  files with no extension, verified on 0.25.0) or use `file.automate.batch` with
  `"includeSubfolders": true` plus `namingComponents` to keep the tree (see
  [recipes.md](recipes.md#folder-batch-resize-sharpen-convert)). The output keeps the
  base name and takes the `--format` extension. `--stop-on-error` halts at the first
  failure and `--error-log FILE` writes the failed inputs and reasons.
- `--out` equal to `--in` is refused unless `--in-place`. Never use `--in-place` unless the
  user explicitly wants the originals replaced.
- The JSON steps can be `[id, params]` pairs, `{"command": id, "params": {…}}` objects
  or bare ids. They come as a list, or wrapped in `{"actions": …}`, `{"steps": …}` or a
  droplet.
- An Actions **set** (`{"actions": [{"name", "steps"}…]}`, the Actions panel's
  `actions.json`) or a Photoshop **`.atn`** file plays the action named by `--action`. The
  name is required when the set holds more than one action. Steps may call other actions
  of the same set.
- Prints `ok    <in> -> <out>` per file and `N succeeded, M failed`, plus per-file
  warnings (`lossy compression`). Exit status is non-zero
  when any file failed.
- Photoshop `.atn` steps that PhotoCraft cannot play are reported. To see what a set
  contains before running it, use `actions.load {"path": "set.atn"}` in a `run` with no
  `--out`. Its `unsupported` list names the steps that won't play.

## droplet

```sh
photocraft-cli droplet <file.pcdroplet> <file-or-dir>… [--out <dir>]
```

Runs a droplet (File › Automate › Create Droplet) on the given files and folders. Without
`--out` it uses the droplet's own output folder, else `<input folder>/droplet-output`. To
create a droplet, use `run --new '{"width":1,"height":1}' --cmd file.automate.createDroplet --params '{"path":"/abs/x.pcdroplet","steps":[[id,params]…],"format":"jpg","quality":10}'`.
It writes the `.pcdroplet` JSON and, on macOS, a double-clickable `.command` shim next
to it. Droplet `quality` is **0..12** (Photoshop's JPEG scale), not 1..100.

## commands

```sh
photocraft-cli commands [--all] [--json] [--filter <text>] [<id|group>…]
```

The engine registry: 1133 commands in 0.25.0. **With no argument it prints only a summary by
group since 0.25.0**; `--all` gives the full list that 0.24.6 printed, a group name
(`commands layerComp`) lists that group, and several ids can be asked for at once. `--filter`
matches the id and label. The lists show no params; `--json` (every command, as before) or an
exact id (`photocraft-cli commands file.new`, which prints its label, menu and `params`
signature) does. `scripts/pc_inspect.py commands
<words…>` shows the signatures of every match. That's the source of truth
whenever this reference and the binary disagree.

## serve

```sh
photocraft-cli serve [--port <port>] [--control-token <64-hex> | --control-token-file <path>] \
  --automation-read-root <dir> --automation-write-root <dir>
```

One headless session that answers JSON lines on stdio (or on `127.0.0.1:<port>`, which
needs a token). See [control-protocol.md](control-protocol.md). Use it through
`scripts/pc_session.py` and `scripts/pc_compose.py`.

## mcp

```sh
photocraft-cli mcp [--headless] [--when-closed launch|headless|error] \
  [--bridge 127.0.0.1:<port>] [--control-token-file <path>] \
  [--automation-read-root <dir>] [--automation-write-root <dir>]
```

An MCP server on stdio. **Since 0.25.0 it refuses to start without both automation roots**
(unless `--bridge` is given), so a client configured for 0.24.6 without them must be updated. It
drives the open PhotoCraft window when the person has allowed agents (ArtCraft Launcher ›
Settings › AI agents) and the window's agent folders lie inside the roots, otherwise it runs headless;
`--headless` forces headless, `--when-closed` picks what happens while the app is closed,
and `--bridge` targets an app started with `--control <port>`. The skill doesn't need it:
`run`, `serve` and `scripts/pc_live.py` cover the same commands without registering an
MCP client. Mention it only if the user wants PhotoCraft as an MCP server in their own
client. A bridged app keeps to its own roots, set at launch or in its preferences.

## perf-report

`photocraft-cli perf-report [--quick] [--out FILE]` (new in 0.25.0) times a fixed set of
operations and writes a JSON report with no names or paths; by its help nothing is sent anywhere.
The skill doesn't need it.

## Formats and quality

| Ext | Layers | Notes |
|---|---|---|
| `.pcraft` | yes | native, lossless |
| `.psd` / `.psb` | yes | text, effects, smart objects, layer comps and variables round-trip |
| `.tif` | with `--tiff-layers` | flat by default; `--tiff-compression` |
| `.png` | no | alpha kept |
| `.jpg` | no | `--quality 1-100`, `--jpeg-format` |
| `.webp` | no | **with `--quality` it is lossy (VP8), without it lossless (VP8L)**; written as an extended (VP8X) file that keeps the resolution |
| `.exr`, `.tga`, `.dpx`, `.dds` | no | `--tga-bits`, `--dpx-bits`, `--dds-compression`, `--dds-mipmaps` |

The CLI's `--quality` is 1..100. Engine params named `quality` (`file.saveACopy`,
`file.export.*`, droplets, `file.automate.batch`) use **0..12**.
