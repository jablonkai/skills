# The headless session (figcraft-cli mcp)

`figcraft-cli mcp --headless` is an MCP server over stdio holding one or more open documents
(without `--headless` it may use the open app; see [cli.md](cli.md#subcommands)).
`scripts/fclib.py`'s `Session` speaks its JSON-RPC directly, so no MCP client has to be
configured; `scripts/fc_session.py` turns a JSON step list into tool calls.

## Tools (0.21.0)

| Tool | Use |
|---|---|
| `open_file {path, variables?, reload?}` | `.figcraft`, `.json` (FigCraft or REST), `.fig`, `.svg`, image → active document; result `opened.warnings` = what an import skipped |
| `save_file {path?}` | `.figcraft`; a `.fig` path writes an experimental copy and keeps the document's own path |
| `run_command {command, params}` | any registry command |
| `batch {commands, label?, onError?}` | one undo step, `{"$step": n}` refs, all-or-nothing; `onError: "continue"` keeps the steps that worked and returns `{ok, result\|error}` per step |
| `create_node`, `set_properties` | `node.create` / `node.set` with inspected results |
| `inspect_document {depth?, allPages?, maxBytes?}` | the layer tree, styles, selection, undo history |
| `get_node {id, depth?, offset?}` | one subtree |
| `export {ids?, path?, format?, scale?\|size?, bleed?, cropMarks?, bleedMarks?, cmyk?, outputIntent?, svgOutlineText?, svgIdAttribute?, contentsOnly?}` | several ids are composited into one image |
| `screenshot {ids?, maxSize?, scale?}` | PNG image content of layers or the page |
| `design_context {ids?}`, `export_assets {ids?, dir, dryRun?}`, `compare_design`, `component_mappings`, `sync_mappings`, `design_documents` | design-to-code hand-off; not used by the scripts (reach them with a `tool` step) |
| `mermaid_to_board {source, x?, y?}` | a Mermaid diagram onto a board; not used by the scripts (use drawio for diagrams) |
| `select`, `undo`, `redo`, `pointer`, `key`, `type_text`, `inspect_ui`, `list_commands`, `wait_for_changes`, `agent_folders` | interactive-style control; rarely needed headless |

## fc_session.py refs

Strings in params are replaced before the call:

- `"@name:Title"` — the one layer named Title (any page).
- `"@name:Home/Headline"` — Headline under the top-level frame Home (used only when no
  layer is literally named `Home/Headline`).
- `"@text:Sign in"` — the one text layer whose characters contain "Sign in".
- `"@type:COMPONENT"` — the one layer of that type.

Zero or several matches stop the run with the candidates listed. Use a `find` step first
when unsure. Relative paths are made absolute against the **current directory**, so run
the script from the folder that holds the files (or pass absolute paths); the `--root`
only confines access.

## Inspect fields

Each layer: `id, name, type (FRAME, TEXT, RECTANGLE, COMPONENT, COMPONENT_SET, INSTANCE,
GROUP, VECTOR, …), x, y (relative to the parent frame), width, height, absoluteBounds,
fills, strokes, effects, cornerRadius, clip, layout {mode, gap, padding, mainAlign,
crossAlign, …}, sizing {horizontal, vertical}, children`. Text adds `characters,
fontFamily, fontStyle, fontSize, lineHeight, letterSpacing, textAlign, textAutoResize,
textStyleRanges`. Instances add `mainComponent` (the main's id) and `mainComponentName`; edited
fields of a layer are listed in `overrides`. Applied styles appear
under `styles {fill, stroke, text, effect, grid}` as style ids (`S:1`); the document's
`styles` list maps ids to names. Large documents come back shallower with a `truncated`
object — read subtrees with `get_node`.
