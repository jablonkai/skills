# Gotchas (NoteCraft 0.0.48)

| Trap | What happens | Fix |
|---|---|---|
| No `--notebooks` | every command works on `~/Documents/NoteCraft`, the person's notes | always pass it, or export `NOTECRAFT_NOTEBOOKS`; the scripts refuse to guess |
| `N="--notebooks $DIR"` then `$N` in zsh | one word: `run` errors "is not key=value", `tree` silently lists the default folder | pass `--notebooks "$DIR"` as two words; use a bash function or an array |
| Markdown body into an `html` page | saved as literal text, no error | check the format in `tree` (`md`/`html`); write HTML inside `<body>` for html pages |
| `notebook.create` without `empty=true` | adds "New Section 1" with an "Untitled page" | `empty=true`, as `nc_build.py` does |
| Import default format | `import …` writes **html** pages | `--format cmgfm` for Markdown pages |
| `page.from_template` | page has no title, folder `untitled-page` (`-2`, `-3`…) | `node.title` after; keep the returned path, the folder is not renamed |
| Calendar without `year`/`month` | made for **this month**, and weeks start on Sunday | pass `year=2027 month=2 week_start=1` (Monday); other templates ignore these keys without an error |
| `page.insert_object` | puts in a **sample** (a pie of Work/Rest/Play, the quadratic formula, an empty code block), not your data | write the block into the body with `page.save` instead, or replace the sample after inserting |
| `page.box_background` on an ordinary page | "the page has 0 boxes" | give the page boxes with `page.containers` first; the `yearly-grid` and `fiscal-year` templates already have them |
| `node.title` | renames the title only; the folder and path stay | use paths from `tree`, never rebuild them from titles |
| Same title twice | second folder is `kickoff-2` | use the path the create command printed |
| `notecraft-cli tree PATH` | PATH ignored, whole tree printed | `run tree.read path=PATH` or `nc_verify.py tree PATH` |
| `page.attach` | copies into `assets/` (+ `NAME.svg` thumbnail), body unchanged | add an image line for `assets/NAME` to the body (Markdown image syntax, or `<img src>` in an HTML page) |
| Paths outside the notebooks folder in MCP (since 0.0.43) | `page.attach`, `page.transcript`, `backup.*`, `task.create`, `calendar.events`, `cloud.folders`, `notebook.open/close`, `notebook.create folder=`: "takes a path outside the notebooks folder and needs the local NoteCraft window", even for a path inside it | `notecraft-cli run`, which counts as the local person; the scripts do this |
| `export.write` | via `run`: "review an export before writing it"; in a session: refused since 0.0.43 | `nc_session.py --export` copies the reviewed files (same bytes as the 0.0.42 export) |
| Export of `notecraft:` or absolute links | the script leaves them as written, so they do not work in the copy; the app's own export makes them relative | see `links_not_portable`; use relative links (`../kickoff/`) or export from the app window |
| Export of a section | folder is `<notebook>-export/<notebook>/…`, and linked pages from other sections come along | expect them; list what `pages` counted |
| Import front matter | Obsidian `tags:` and other front matter are dropped (`tags: []`) | mention it; re-add tags as `#tag` words if they matter |
| `page.load` header | first line is `cmgfm page "T" (N characters)` | `tail -n +2` before reusing the body |
| `OLD=$(… page.load …)` as `expected_body` | `$(…)` strips the body's final newline, so the save is refused as changed elsewhere | keep it with the `printf x` form in [recipes.md](recipes.md#rewrite-or-append-to-one-page) |
| MCP vs `run` output | `page.load`, `notebook.check` are JSON in MCP, text in `run`; `backup.*` run only through `run`, so text | parse both (the scripts do) |
| `page.versions` | not one version per save: quick successive saves keep no intermediate copies; a restore snapshots the current body first | keep the loaded body yourself, or `backup.now` before bulk rewrites |
| `expected_body` mismatch | "This page changed in another window or on disk…" exit 1 | reload, merge, save again |
| Read-only or hard-linked `settings.toml` | every settings change fails since 0.0.43 (vendor notes, not reproduced); a `settings.toml.lock` beside it is normal | make the file writable, a single plain file |
| Page file that is a symbolic link | since 0.0.45 `page.save` writes through a link that stays inside the notebook (vendor notes) and refuses one that leaves it ("is a link to a file outside its notebook, so it was not saved", exit 1); 0.0.44 replaced the link with a plain copy, so the linked file missed the edit | edit the linked file itself, or put a plain file in its place |
| Read-only page | `page.save` fails "this page is locked read only" | `page.read_only locked=false`, save, lock again if it was locked |
| `node.delete disposition=permanent` outside a protected section | "section protection changed, review the deletion again" | plain `node.delete` recycles; `recycle.purge` to remove for good |
| `backup.restore node=…` | "the notebook this backup came from is not open" when the notebook was recreated (new id) | restore the whole backup (no `node`) as a new notebook |
| `task.create`, `backup.now` folder | created if missing; same title → `-2.ics` | expect the suffix, list the folder |
| Tags | `#important ` counts only at the start of a line, list item or To Do, with the space after; `mid #important word` and `#ideas` are not tags | start the line with the tag word and a space |
| Bare `<` in an HTML page (`a < b`) | up to 0.0.43 the app's HTML reader could drop the words after it (vendor notes); `page.save` and `page.load` keep it as written in both | write `&lt;` |
| `notecraft-cli --help` with no notebooks folder named | hangs (0.0.43 to 0.0.48) | `notecraft-cli` alone prints usage |
| Front matter in `body` | duplicated metadata block on the page | send only the part after the front matter / inside `<body>` |
| Running the app binary | `/Applications/NoteCraft.app/Contents/MacOS/notecraft` with any flag opens the window | do not call it to probe; the skill stays headless |
