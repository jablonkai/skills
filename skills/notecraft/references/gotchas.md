# Gotchas (NoteCraft 0.0.42)

| Trap | What happens | Fix |
|---|---|---|
| No `--notebooks` | every command works on `~/Documents/NoteCraft`, the person's notes | always pass it, or export `NOTECRAFT_NOTEBOOKS`; the scripts refuse to guess |
| `N="--notebooks $DIR"` then `$N` in zsh | one word: `run` errors "is not key=value", `tree` silently lists the default folder | pass `--notebooks "$DIR"` as two words; use a bash function or an array |
| Markdown body into an `html` page | saved as literal text, no error | check the format in `tree` (`md`/`html`); write HTML inside `<body>` for html pages |
| `notebook.create` without `empty=true` | adds "New Section 1" with an "Untitled page" | `empty=true`, as `nc_build.py` does |
| Import default format | `import …` writes **html** pages | `--format cmgfm` for Markdown pages |
| `page.from_template` | page has no title, folder `untitled-page` (`-2`, `-3`…) | `node.title` after; keep the returned path, the folder is not renamed |
| `node.title` | renames the title only; the folder and path stay | use paths from `tree`, never rebuild them from titles |
| Same title twice | second folder is `kickoff-2` | use the path the create command printed |
| `notecraft-cli tree PATH` | PATH ignored, whole tree printed | `run tree.read path=PATH` or `nc_verify.py tree PATH` |
| `page.attach` | copies into `assets/` (+ `NAME.svg` thumbnail), body unchanged | add an image line for `assets/NAME` to the body (Markdown image syntax, or `<img src>` in an HTML page) |
| `export.write` via `run` | "review an export before writing it" | prepare and write in one session: `nc_session.py --export` |
| Export of a section | folder is `<notebook>-export/<notebook>/…`, and linked pages from other sections come along | expect them; list what `pages` counted |
| Import front matter | Obsidian `tags:` and other front matter are dropped (`tags: []`) | mention it; re-add tags as `#tag` words if they matter |
| `page.load` header | first line is `cmgfm page "T" (N characters)` | `tail -n +2` before reusing the body |
| MCP vs `run` output | `page.load`, `notebook.check`, `backup.*` are JSON in MCP, text in `run` | parse both (the scripts do) |
| `page.versions` | not one version per save: quick successive saves keep no intermediate copies; a restore snapshots the current body first | keep the loaded body yourself, or `backup.now` before bulk rewrites |
| `expected_body` mismatch | "This page changed in another window or on disk…" exit 1 | reload, merge, save again |
| Read-only page | `page.save` fails "this page is locked read only" | `page.read_only locked=false`, save, lock again if it was locked |
| `node.delete disposition=permanent` outside a protected section | "section protection changed, review the deletion again" | plain `node.delete` recycles; `recycle.purge` to remove for good |
| `backup.restore node=…` | "the notebook this backup came from is not open" when the notebook was recreated (new id) | restore the whole backup (no `node`) as a new notebook |
| `task.create`, `backup.now` folder | created if missing; same title → `-2.ics` | expect the suffix, list the folder |
| Tags | `#important ` needs the space after; `#ideas` is not a tag | write the tag word then a space |
| Front matter in `body` | duplicated metadata block on the page | send only the part after the front matter / inside `<body>` |
| Running the app binary | `/Applications/NoteCraft.app/Contents/MacOS/notecraft` with any flag opens the window | do not call it to probe; the skill stays headless |
