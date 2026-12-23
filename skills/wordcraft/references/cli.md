# wordcraft-cli reference (0.22.0)

All behaviour below was verified against wordcraft-cli 0.22.0 on macOS. Since 0.22.0
`<subcommand> --help` prints that subcommand's own flags. There is still no `describe` for
registry commands: use `scripts/wc_commands.py`.

## Exit codes (changed in 0.22.0)

| Code | Meaning |
|---|---|
| 0 | success; `validate`: PASS |
| 1 | the command failed: unknown id, bad command params, missing file, a `--strict` refusal (3 up to 0.21.0), `validate` FAIL or INCOMPLETE (2 and 3 up to 0.21.0) |
| 2 | usage error: unknown flag, `--page 0`, `--cmd` params that aren't a JSON object, unknown template name, `convert --strict` to something other than pdf/png, `mcp` without both roots, no arguments |

Errors read `error: …` on stderr (`wordcraft-cli: …` up to 0.21.0); `wrote PATH` goes to stdout.

## Subcommands

| Command | What it does |
|---|---|
| `convert IN OUT [--markup] [--update-fields] [--strict] [--format wordml2003\|flatopc]` | Format conversion by extension. `--update-fields` refreshes unlocked fields first. `--markup` adds comments beside each page and revision marks in pdf/png, or a comment list in html/md/txt. `--strict` (pdf/png output only, 0.19.0+) writes nothing and exits 1 if a character can't be drawn or a picture is missing or undecodable; the report is one JSON line on stderr |
| `info FILE` | JSON: pages, words, paragraphs, sections, comments, trackChanges, properties |
| `text FILE [--include-stories]` | Plain body text. Tracked deletions are left out. `--include-stories` (0.22.0+) adds headers, footers and comments under `[header 2]`, `[footer 3]`, `[comment 0]` labels |
| `inspect FILE` | Structure JSON (below) |
| `render FILE OUT.png [--page N] [--scale S] [--strict]` | One page to PNG. Pages are 1-based; scale is px per pt (default 2). `--strict` as for `convert` |
| `run [--file F \| --template NAME] [--script FILE\|-] --cmd 'id={json}' … [--save OUT …] [--page N] [--scale S] [--print] [--author NAME]` | Runs commands headless, then saves. `--save` repeats (0.20.0+). `--print` prints each command's result. A PNG save uses `--page` (default 1) and `--scale` (default 2) |
| `commands [--json]` | The registry (686 ids in 0.22.0). Filter it with `scripts/wc_commands.py` |
| `parity [--markdown]` | Feature-catalogue coverage |
| `validate FILE [--json]` | Structural integrity check of a .docx package. Exit 0 for PASS, 1 for anything else (read `verdict` to tell FAIL from INCOMPLETE). `--json` gives `verdict`, `findings`, `checks_run` |
| `mcp --automation-read-root DIR --automation-write-root DIR [--author NAME]` | MCP server on stdio with a headless session. Both roots are required since 0.20.0 (also with `--headless`); `--connect HOST:PORT` is ignored (see below) |
| `zotero <command> FILE …` | Zotero citation commands (needs Zotero running) |

Password-protected files take `--password-file PATH` or `WORDCRAFT_PASSWORD`. A
`--password` given on the command line is visible to other processes.

## Formats

- **Read:** docx, doc, odt, rtf, html, mht (0.15.0+), md, tex, txt, json, xml (Flat OPC / Word 2003 XML).
- **Write:** docx, pdf, odt, rtf, html, md, tex, txt, json, png, xml.
- **Not supported:** `.doc` output and reading PDF.
- **Markdown in:** `#`→Heading1, `##`→Heading2, `###`→Heading3, pipe tables → `TableGrid`, lists, `**bold**` and `*italic*` as run props.

## `run`

- `--cmd 'id={json}'` can repeat. An id with no params is written `--cmd caret.docEnd`.
- `--save` can repeat (0.20.0+): the files are written in order, after the script's own `save` list. Up to 0.19.1 only the first was written.
- `--script FILE` runs first, then any `--cmd`:

```json
{"file": "in.docx",            // or "template": "report" (built-in name); neither = blank
 "commands": [{"command": "id", "params": {}}, "id-without-params"],
 "save": ["out.docx", "out.pdf"]}
```

- `template` and `--template` take only `blank`, `sample`, `letter`, `resume` or `report` since 0.22.0; a file path, accepted up to 0.21.0, is a usage error. For a .dotx/.docx template, make the first command `file.newFromTemplate {"path"}` (relative to the cwd), or use `file` and save elsewhere.
- Relative `file`/`save` paths in the script resolve against the script file's folder. With `--script -` (stdin), use absolute paths.
- Paths **inside command params** (`mailings.recipients {"path"}`, `mailings.finish {"path"}`, `file.open {"path"}`, …) resolve against the shell's cwd, not the script's folder: run from that folder or pass absolute paths.
- `--author NAME` sets the author of new tracked changes and comments. Without it they are "WordCraft User". The `file.setAuthor` command does the same.
- `file.new` and `file.open` open another document and make it the active one; later commands and the `save` list act on the active document. `view.switchWindows` lists the open documents and, with `{"id": N}`, activates one.
- An unknown id stops the run with exit 1: ``error: font.bold: unknown command `font.bold` ``.

## `inspect` JSON

```text
blocks[]      {index, type: paragraph|table, style, text, len,
               runs[] {start, end (UTF-8 byte offsets), props {bold, italic, ins: n, del: n, …}},
               objects[] {type: field (instr, result, locked) | commentStart/End (id) | bookmarkStart/End (name) | …},
               table: rows, cols, cells [[text]]}
parts[]       {id, kind: header|footer|comment|footnote|…, text}
sections[]    {endBlock, props {pageW, pageH, margins…, headers {default, even, first: part id}, footers {…}}}
comments, pages, words, trackChanges, properties, selection, canUndo, canRedo, defaultLanguage
```

- Run offsets are bytes. Convert with `len(text[:i].encode())`.
- Revisions and comments carry **no author** here. Read the authors with `scripts/wc_verify.py doc`, which parses the package XML, or with `run --file F --cmd review.changes --cmd review.comments --print`.

## Story positions

`Pos = {"story": "body" | {"part": ID}, "path": [block, (row, cell, block)…], "off": byte}`.
Part ids come from `inspect.parts` or `sections[].props.headers`. For example,
`caret.set {"pos": {"story": {"part": 1}, "path": [0], "off": 0}}` puts the caret in
header part 1. Story-scoped commands (`references.updateFields` without `all`, and
`edit.replaceAll` up to 0.20.1) then act on that story.

## MCP server (`wordcraft-cli mcp`)

| Tool | Arguments |
|---|---|
| `list_commands` | `query` filter |
| `execute` | `command`, `params` |
| `batch` | `commands: [{command, params}]`, `keepGoing` |
| `new_document` | `template: blank\|sample\|letter\|resume\|report` |
| `open_document` | `path`, `password` |
| `save_document` | `path` (omit: save in place) |
| `type_text` | `text`, `paragraphs` (true: each line a paragraph, one undo step) |
| `select_text` | `text`, `occurrence` (1-based) |
| `get_text` | none |
| `inspect_document` | none |
| `render_page` | `page`, `scale` (px per pt, default 1) |
| `insert_table` | `values` (rows of equal length, max 1000 × 63), `header`, `style` (default GridTable1Light): a filled table in one call, as `insert.spreadsheet`; the caret stays in cell (0,0), so `caret.docEnd` before typing on |
| `parity` | none: command coverage of the feature catalogue |
| `list_documents` | none: open documents with `id`, `title`, `path`, `dirty`, `active` (0.20.2) |
| `agent_folders` | none: `read_folder` / `write_folder` the session may use (headless: the two roots) |
| `screenshot`, `click`, `key`, `ui_inspect` | open app only (AI agents route below) |

- File access is confined to `--automation-read-root` / `--automation-write-root`. Since 0.20.0 both must be given, or `mcp` exits at once (`give both --automation-read-root DIR and --automation-write-root DIR`); the same folder may be both. A path outside a root is refused with `automation path rejected`.
- `scripts/wc_session.py` is a ready client.
- Since 0.20.2 a session can hold several documents: `new_document` / `open_document` open another beside the first, `list_documents` lists them, and `doc: ID` on `execute`, `batch`, `type_text`, `select_text`, `get_text`, `inspect_document`, … targets one. `file.closeDocument {"id"?, "force"?}` closes one (unsaved changes are an error without `force`).
- **Open-app route (0.22.0+):** plain `mcp` drives the open WordCraft window while the person has turned on File › Options › Agents › Let AI agents use this window (off by default) **and** both roots are the window's agent folders (`Documents/ArtCraft/Agents/WordCraft` by default); otherwise it is a headless session in the roots. In 0.20.2 and 0.21.0 the switch was ArtCraft Launcher › Settings › AI agents. `--when-closed launch|headless|error` decides what happens while the app is closed. `--headless` forces a headless session whatever that setting says, so `wclib.Session` always passes it. Not verified here: the switch is the person's to turn on.
- `--connect HOST:PORT` is deprecated and ignored since 0.20.2: it prints a warning and the address is not used; since 0.21.0 the warning says it "will be removed in the next release" (0.22.0 still accepts it), so expect a usage error later. 0.20.0 and 0.20.1 refused it; up to 0.19.1 it bridged to an app started with `--control`.
