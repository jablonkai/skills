# cadcraft-cli 0.22.1 reference

Universal binary at `~/.local/bin/cadcraft-cli`. `cadcraft-cli --version` prints
`cadcraft-cli 0.22.1 (<commit>)`. `--help`/`-h`/`help` print the usage to stdout and exit 0; bad
usage prints an error and the usage line to stderr and exits 2. Since 0.14.0 every subcommand has
its own `--help` (`cadcraft-cli run --help` lists the flags and the `{last}` chaining).

## Subcommands

| Command | Does |
|---|---|
| `info [--compact] FILE.dxf|dwg|svg|svgz|pdf` | JSON summary: `counts` by type, `entityCount`, `extents` `[[x0,y0],[x1,y1]]`, `layers` (name, color, linetype, on/frozen/locked), `blocks`, `layouts`, `dimStyles`, `textStyles`, `linetypes`, `view`, `skipped` (`{count, sections}` not read), `readNotes`. No units field — use ezdxf `$INSUNITS`. |
| `convert IN OUT [FRAMING]` | IN: DXF/DWG/SVG/SVGZ (an SVG imports as polylines), or a PDF (page 1 as editable vectors, [formats.md](formats.md)). OUT by extension: dxf, dwg, dwt, svg, png, pdf. Writes over OUT without asking; OUT == IN exits 2 unless `--in-place`. An image output warns on stderr about entities it can't draw — report those. |
| `run [FILE… | --sample | --metric] [--script TEXT] [--script-file F.scr] [--cmd 'id {json}']… [--in-place] [--save OUT] [--export OUT.(png|svg|pdf)] [FRAMING]` | Opens each FILE in order, the last one current (or a new drawing: MEASUREINIT units, imperial out of the box; `--metric` for mm, `--sample` for a demo), runs scripts and commands **in command-line order**, then saves/exports. A `--cmd` param value of exactly `"{last}"` (at any depth, e.g. `"handles":["{last}"]`) becomes the last handle an earlier `--cmd` returned; with none the run fails. |
| `commands [FILTER]` | JSON list: `id`, `aliases`, `label`, `menu`, `params` (signature text), `interactive`, `enabled`, `shortcut`. Use `scripts/cc_commands.py`. |
| `sample (bracket|floorplan) OUT.(dxf|dwg|svg|png)` | Demo drawings. `bracket`: 46 entities, hatches, dims, notes MText, no blocks. `floorplan`: 16 entities on A-WALL/A-DOOR/A-GLAZ/A-ANNO…, 2 texts (LIVING ROOM, BEDROOM), no blocks. |
| `mcp [--headless] [--when-closed launch|headless|error] [--connect HOST:PORT [--lazy] [--launch]] [--automation-read-root DIR] [--automation-write-root DIR]` | MCP server on stdio. `--headless`: in-process backend, never the open window (what the scripts use). Without it, since 0.22.1, the server drives the **open CADCraft window** while ArtCraft Launcher › Settings › AI agents allows it, else runs headless; `--when-closed` picks what happens when agents are allowed but the app is closed. The two root flags (headless only, each repeatable) confine every path the session reads or writes ([security.md](security.md)). `--connect` (deprecated, to be removed; exits 2 together with `--headless`): bridge to the app's token-authenticated control port — not used by this skill ([security.md](security.md)). |
| `perf [N | FILE]` | Performance diagnostics only. |
| `roundtrip [FILE|FOLDER] [--out DIR]` | Corpus check: opens each DXF/DWG, saves DXF and DWG, reopens, compares; writes `report.md`/`report.json` (default `report` beside the files). Not used by this skill. |

Settings flags on `convert`/`run`/`sample`/`mcp` (not `info`, which rejects them): `--config-dir DIR` (env
`CADCRAFT_CONFIG_DIR`; plotter configs live in `plotters/`), `--fontalt FONT`,
`--fontfallback A,B` (envs `CADCRAFT_FONTALT`, `CADCRAFT_FONTFALLBACK`).

## Framing (png, svg, pdf; always model space)

- `--view extents` — fit the drawing extents.
- `--view current` — the current view (last ZOOM/PAN/`view.set`; a freshly opened
  drawing's view is its extents + 10 %).
- `--window x0,y0,x1,y1` — that rectangle in drawing units (x0<x1, y0<y1), centred and
  scaled without distortion.
- Default differs: `convert` fits extents; `run --export` uses the current view **if the
  commands changed it**, else extents. Always pass one explicitly.
- `--window`/`--view` without an image output is an error (exit 2).
- **Write a negative `x0` as `--window=-10,0,10,5`** (the `=` form): `--window -10,…` fails with
  `unexpected argument '-1' found` (checked on 0.22.1; the scripts already pass the `=` form;
  `--help` documents it since 0.17.0). The same holds for a dash command: write
  `--cmd='-attedit {…}'`, since `--cmd '-attedit …'` fails with `unexpected argument '-a'`.
- PNG is 2400×1600 RGBA on a dark background with layer colours, like the app's model
  space. PDF via `convert`/`--export`/`save` is one page, white, landscape: A4 for a
  metric drawing, Letter for an imperial one.
  For paper size, scale or a layout use the `exportpdf`/`plot` command.

## Output and exit codes

- `run`: each `--cmd` prints its JSON result as one line on **stdout** (commands that
  return nothing print nothing — e.g. `layer.new`); script echo (`Command: LINE`,
  prompts) goes to **stderr**; `wrote OUT (N bytes)` per file.
- First failing command or script line (`unknown command`, `invalid parameters for
  \`x\`: …`) → message, **exit 1, nothing saved**.
- `info`/`run` on a missing file: `invalid parameters for \`open\`: … No such file`, exit 1.

## MCP tools (headless session, used by `cc_session.py`)

| Tool | Args | Returns |
|---|---|---|
| `new_drawing` | `metric?` | `{index, title}` |
| `open` | `path` (a PDF opens its first page) | `{entities, index, saved_view, warnings}` |
| `execute` | `command`, `params` | the command's JSON (`{handle}` for most draw commands) |
| `command_line` | `text` | command-line state (`output`, `prompt`, `running`) |
| `script` | `text` | `{output, state}` |
| `list_commands` | `filter?` | as `commands` |
| `inspect_drawing` | `entities?`, `limit?` | as `info`, plus `entities` with handles |
| `query_entities` | `type?` (`Insert` and `Block Reference` both match block references), `layer?`, `selected?` (the current selection), `window?`, `crossing?`, `xdata?`, `limit?`, `offset?` | `{count, returned, entities}` — `returned < count` means pass a larger `limit` |
| `find_text` | `query?` (the filter since 0.21.0; `contains?` is still accepted), `layer?`, `window?`, `limit?`, `offset?` | texts, MText, attributes (with `tag`), leaders |
| `render` | `path?`, `window?`, `width?`, `height?`, `fit?`, `background?` (`dark` default, `white`, `paper`, `#rrggbb`), `plot_style?` (e.g. `monochrome.ctb`) | PNG (default 1600×1000) |
| `save` | `path?` | DXF/DWG by extension (`version` 2018); .pdf/.svg/.png export instead |
| `cancel` | — | Escape |
| `agent_folders` | — | the folders the session may read and write |

Errors come back as `isError: true` with a text message; the session stays usable.
