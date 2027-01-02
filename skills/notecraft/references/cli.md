# notecraft-cli 0.0.48 reference

There is no `--help` and no `help`: with a notebooks folder named they fail as an unknown
command, without one `--help` hung until killed. `notecraft-cli` alone prints the usage line. Only the
`import` subcommands have `--help`.

```text
notecraft-cli commands | run ID key=value ... | tree | check NOTEBOOK | search TEXT | sample
            | open PATH [--connect PORT] | import onenote [SOURCE] | import joplin SOURCE.jex
            | import obsidian VAULT | mcp [--connect PORT]        (add --notebooks FOLDER)
```

| Subcommand | Does |
|---|---|
| `commands` | the registry as text: id, label, indented params (~17 KB; use `nc_commands.py`) |
| `run ID k=v …` | one engine command, and the only headless route for paths outside the notebooks folder; values with spaces need shell quotes (`body="…"`, `$'…\n…'` for newlines) |
| `tree` | every notebook, indented: `Title  [kind, md\|html]  path`. Ignores a PATH argument |
| `check NB` | `notebook.check`: `checked N nodes, 0 problems` |
| `search TEXT` | page title + absolute path + a lower-cased snippet |
| `sample` | writes demo notebooks (Archive, My Notebook) into `--notebooks` |
| `open PATH` | shows a page in a window; needs the app binary beside the CLI (`/Applications/NoteCraft.app/Contents/MacOS/`) or `--connect PORT` |
| `import …` | see below |
| `mcp` | stdio MCP server over `--notebooks` (what `nc_session.py` drives) |

`--notebooks DIR` can go before or after the subcommand. `NOTECRAFT_NOTEBOOKS=DIR` does the
same. Neither given: `~/Documents/NoteCraft`, the person's own notes. Settings live in
`$XDG_CONFIG_HOME/notecraft/settings.toml` (default `~/.config/notecraft/`), or the file
`NOTECRAFT_SETTINGS` names; set `XDG_CONFIG_HOME` to a scratch folder in tests so the
person's recent-notebook list and default format are not touched.

`run` exit codes: 0 ok, 1 with `error: …` on stderr. Outputs are plain: `node.create` and
`notebook.create` print the absolute folder made, `page.save` the saved timestamp,
`page.load` a header line `cmgfm page "Title" (N characters)` then the body.

## Imports

All three read the source only and write into `--to FOLDER` (default `--notebooks`), and
all take `--format html|cmgfm` (default **html**: pass `cmgfm` for Markdown pages),
`--existing skip|keep|replace` (default skip), `--only WORD` (repeatable) and `--dry-run`.

- `import obsidian VAULT [--notebook NAME]`: one notebook named after the folder; a folder
  of notes → section, of folders → section group; notes beside subfolders go in a section
  **Notes**. `[[Wikilinks]]` become page links, embeds are copied into `assets/`; front
  matter and `%%comments%%` are dropped; `.obsidian`, `.trash` skipped. Deep vaults import at once
  since 0.0.45 (a note 40 folders down: 0.0.44 was still planning after 25 s). Notes more than 64
  folders down are left out, and 0.0.45 reports them (vendor notes, not exercised).
- `import joplin SOURCE.jex [--notebook NAME]`: top-level Joplin notebooks → notebooks,
  resources → `assets/`. Since 0.0.45 (vendor notes, not exercised) a notebook that fails is listed
  as skipped with its error and the rest still import; 0.0.44 stopped there with no report.
- `--existing replace` builds the new OneNote section first and recycles the old one since
  0.0.43 (vendor notes, not exercised); 0.0.42 deleted it first.
- `import onenote [SOURCE] [--all-versions]`: a folder of `.one` files (searched all the
  way down), one `.one`, or a `.onepkg`. OneNote 2016-style files only; on macOS SOURCE
  is required. Since 0.0.44 (vendor notes, not exercised) a line with two known tags keeps the
  second as text (`#important Remember for later: …`), and pictures or files that could not be
  stored are counted under "not carried over"; 0.0.43 dropped both silently, so re-import a
  section made with it if tags or pictures are missing.

The importer prints `notebooks made / sections / pages`, then `pictures / attached files /
links between pages`: compare them with the source count.

## Folder format

```text
<notebooks>/<notebook>/_node.toml         kind, title, id, format, created
            <section-group>/_node.toml    kind, title, id, order
              <section>/_node.toml
                <page>/index.md | index.html   + assets/  + subpage folders
```

A Markdown page has YAML front matter (`id`, `title`, `order`, `created`, `updated`,
`tags`, `authors`, `edited-by`); an HTML page carries them as
`<meta name="notecraft:…">` in `<head>`. NoteCraft edits only the body. Folder names are
lower-case slugs of the title (accents kept), max 64 chars; a repeated title gets `-2`.
Order follows `order` (10, 20, …; `node.renumber` respaces them).

## MCP tools (`notecraft-cli mcp`)

`list_commands`, `execute {command, params}`, `tree {path}`, `search {query, limit}`,
`read_page {path}`, `write_page {path, body}`, `new_notebook`, `new_node`, `check`, `open`,
and window-only `inspect`, `close_dialog`, `screenshot` (need `--connect`). Resources:
`notecraft://commands`, `notecraft://page/{path}`. Through `execute`, `page.load`,
`notebook.check` and `export.prepare` answer in JSON.

Since 0.0.43 a session, and the app's control channel, refuse every command that takes a path
outside the notebooks folder (list in [gotchas.md](gotchas.md)); `notecraft-cli run` accepts
them. 0.0.46 adds three commands (`page.insert_calendar`, `page.insert_object`,
`page.box_background`, all of which a session accepts) and the calendar parameters of
`page.from_template`; nothing was removed, and the usage line and the ten MCP tools are the same as
in 0.0.45. 0.0.47 changes nothing headless: its registry, usage line, `import` help and MCP tools are
identical to 0.0.46 (its notes list only changes in the app window, such as pasting and stickers). 0.0.48 is
identical headless too, in all of these and in the output of this skill's build, save, import, export and
backup steps; its fixes (table cells, empty lines on reopening a page) are in the app window, and `page.save`
and `page.load` keep empty lines as written in both.
