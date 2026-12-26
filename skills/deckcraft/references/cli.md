# deckcraft-cli 0.21.0

`deckcraft-cli help SUBCOMMAND` explains any subcommand; this page is what the help
leaves implicit. Slides are 960 × 540 pt by default (16:9); positions are points, x right,
y down, a rect is `[x, y, w, h]`.

## Subcommands

| Subcommand | What it does |
|---|---|
| `info FILE` | JSON: `slides` (index, id, title, layout, shapes count, notes, hidden, transition, animations), `layouts`, `theme`, `fonts`, `sections`, `media`, `slideSize`. The read-back oracle. |
| `render (FILE \| --sample) [--slide N \| --all] [--scale S] [--edit] [--transparent] OUT` | PNG of slide N (0-based, default 0), or `--all` into folder OUT as `slide-01.png …`. `--scale` is px per point (2 → 1920×1080). `--edit` also draws placeholder prompts. |
| `render-transition FILE --slide N --t 0.25,0.5 [--width PX] OUT.png` | Frames of the transition *into* slide N; several times write `OUT-t0.250.png` … |
| `convert IN OUT` | By OUT's extension: `.deckcraft`, `.pptx`, `.pdf`, `.md`/`.txt` (outline), `.png`/`.jpg`/`.jpeg` (first slide), `.gif` (one frame per slide); also `.potx`, `.ppsx` and `.rtf`, which the help leaves out. Anything else is refused with the list. |
| `run [--in FILE \| --sample] --cmd ID=JSON … [--save OUT] [--export OUT [--export-params JSON]] [--print]` | Commands in order on one presentation, then save and/or export. |
| `commands [FILTER]` | One line per command: `id — Label: {params} → answer`. ~39 KB unfiltered; use `scripts/dk_commands.py`. |
| `describe ID` | One command's parameters, where it lives in the app, and how `run` calls it. |
| `app [--port P] ID [JSON]` / `app --method M [JSON]` | Sends one request to an app started with `deckcraft --control P`; since 0.21.0 it needs the app's token (not used by this skill; see security.md). |
| `mcp [--headless] [--when-closed launch\|headless\|error] [--sample] [--automation-read-root DIR]… [--automation-write-root DIR]…` | MCP server on stdio. Pass `--headless` or the roots: see [MCP tools](#mcp-tools-deckcraft-cli-mcp). |
| `bench (FILE \| --sample) [--runs N] [--json]`, `links`, `--version` | Timing, project links, version. |

If the reader of their output closes early (`| head`), `run`, `render`, `render-transition`
and `convert` still finish the work; the exit status reflects the work, not the output.

## `run` in detail

- Without `--in` or `--sample`, `run` starts from a **new presentation with one empty
  title slide** (default theme). `file.new {theme?, template?, size?, blank?}` inside the
  run replaces it with another new one — still with one starter slide, unless
  `blank: true`, which leaves the deck with no slide at all.
- `--cmd-file FILE` (0.14.1): one `ID=JSON` per line, `#` comments, no shell quoting; mixes with `--cmd` in order.
  Lines up to 16 MiB (embedded media data), CRLF and a BOM are accepted, and errors name
  the line (`cf.txt:3: slide.new: bad JSON …`).
- `--cmd ID=JSON`: quote the JSON for the shell; an id with no params is just `ID`.
  Build long JSON with `python3 -c 'import json; print(json.dumps(…))'` or use the
  scripts, so quotes and newlines (`\n` = new paragraph, `\t` at line start = bullet
  level) survive.
- `--print` prints `ID → answer` per command (inserted shape ids, `slide.inspect` JSON,
  `text.replace` counts). Parse the answer with `line.split(" → ", 1)[1]`.
- **One failing command stops the run and nothing is saved** (exit 1, `deckcraft-cli:
  invalid parameters for \`text.set\`: no such shape`).
- `--save OUT`: an editable presentation, `.deckcraft` (keeps everything), `.pptx`, `.potx`
  or `.ppsx`. Since 0.21.0 anything else is refused (`DeckCraft cannot save this file type as
  a presentation`), where 0.20.0 wrote `.pdf`, `.md`, `.txt`, `.rtf` and `.gif` too.
  `--save` and `--export` can both be given.
- `--export OUT`: `.png`/`.jpg` = **the current slide**; `.pdf`, `.pptx`, `.gif`, `.md`,
  `.txt`, `.rtf` = the deck. `--export-params` takes `file.export` options as one JSON object.

## file.export options (also `--export-params`, MCP `export`)

| Option | Values |
|---|---|
| `format` | `png`, `jpeg`, `pptx`, `deckcraft`, `outline`, `txt` (outline with CRLF line ends), `rtf`, `pdf`, `gif` (else from the extension). Since 0.21.0 a format that contradicts the path's extension is refused |
| `slide` / `all` | png/jpeg: one slide (0-based) or every slide (`all: true` writes `NAME1.png`, `NAME2.png` … next to `path`) |
| `scale`, `dpi` | px per point for images |
| `layout` | pdf: `slides` (default), `notes` (notes pages, Letter portrait by default), `handouts` (`perPage` 1/2/3/4/6/9) |
| `paper`, `orientation` | pdf notes/handouts: `letter`, `a4`, `legal`, `a3`; `portrait`/`landscape` |
| `slides` | a list of **0-based** indices `[0, 2]`, or a **1-based** range string `"1-3,5"` |
| `includeHidden` | include hidden slides (left out by default) |
| `textLayer`, `frame`, `transparentBackground` | pdf text layer; slide frame; png without background |
| `width`, `secondsPerSlide`, `loop` | gif: px 16–3840 or `small`/`medium`/`large`/`extraLarge`; 0.1–600 s (default 5); loop forever (default) |

## MCP tools (`deckcraft-cli mcp`)

`run_command {command, params}` runs any registry command; `batch {commands:[{command,
params}], keepGoing?}` runs several. Convenience tools: `new_presentation {theme?,
blank?}`, `open_presentation {path}`, `save_presentation {path}` (`.deckcraft`, `.pptx`, `.potx`, `.ppsx`),
`export {…file.export options}`, `inspect_document`, `inspect_slide {index}`,
`render_slide {slide, scale, edit?}` (returns the PNG), `add_slide`, `go_to_slide`, `add_shape`,
`add_text_box`, `set_text`, `insert_picture`, `insert_table`, `insert_chart`, `select`,
`list_commands {filter}`, `list_presentations` and `agent_folders` (both new in 0.21.0; the
second names the folders a session may read and write). `screenshot` and `call_app` need the
open window. The
input-style tools `select_tool`, `pointer`, `key` and `type_text` (27 tools in all) mimic
mouse and keyboard; the scripts don't use them.

- **Which presentation a session works on:** since 0.21.0 a plain `mcp` sends its calls to the
  open DeckCraft window while AI agents are allowed in ArtCraft Launcher › Settings, and may
  start the app when it is closed (`--when-closed` overrides that preference). `--headless`,
  `--sample` and the automation roots never use a window. 0.20.0 rejects `--headless`.
- `--automation-read-root DIR` / `--automation-write-root DIR` confine every file read
  (open, pictures, media) and write (save, export). Each may be repeated since 0.14.1 (0.13.1: once). A root
  left out grants none of that access (`automation filesystem access is not granted:
  write authority is absent`); a path outside is refused with `automation path
  rejected: outside the write roots …`. Roots conflict with `--connect`,
  which is deprecated and will be removed.
- The scripts in this skill speak MCP through `dklib.Session` so one presentation stays
  open across many commands — shape ids from `slide.inspect` stay valid — and file
  access stays in the task's folders.
