---
name: notecraft
description: 'Automate NoteCraft, the OneNote-style notebook app that keeps notes as plain folders, headless with notecraft-cli: build notebooks, section groups, sections and pages (Markdown or HTML) from a spec or a folder of notes, with templates, paper, colours and attached pictures and files; read, write and search pages; list open To Do items and other tags across notebooks; import Obsidian vaults, Joplin .jex exports and OneNote .one/.onepkg files; export, back up, restore versions and recycled pages; make .ics follow-up tasks; every result read back and checked with notebook.check. Use when the user mentions NoteCraft or notecraft-cli, or wants a notebook built, filled, searched, imported or exported with it: "put these meeting notes into a NoteCraft notebook", "list my unchecked to-dos in NoteCraft", "import my Obsidian vault into NoteCraft", "back up the Work notebook". Not for Apple Notes (apple-notes), Obsidian vault editing without NoteCraft (obsidian-cli), Notion, or Word documents (wordcraft).'
summary: "automate NoteCraft headless with notecraft-cli — notebooks, sections and Markdown or HTML pages from a spec with templates, paper and attachments, page read, write and search, open To Do and tag reports, Obsidian, Joplin and OneNote import, export, backup and version restore, .ics follow-up tasks, read-back and notebook.check verified"
category: office
compatibility: "Built for NoteCraft 0.0.48 and notecraft-cli 0.0.48 on macOS; helper scripts need Python 3.9+. Pre-1.0, so command ids and outputs may change."
risk: medium
tags: [notecraft, notes, notebooks, onenote, markdown, obsidian, joplin, todo, headless]
license: GPL-3.0-only
metadata:
  version: "2.1.2"
  author: "Tamás Jablonkai"
---

# NoteCraft via notecraft-cli

NoteCraft is a OneNote-style notebook app whose notes are ordinary folders: a notebook
holds section groups and sections, a section holds pages, and a page is a folder with
`index.md` (CommonMark + GFM, "cmgfm") or `index.html` plus an `assets/` folder. Every
menu action is one of 77 engine commands, run headless by `notecraft-cli run ID key=value`
or inside an MCP session. Verified against **NoteCraft 0.0.48 / notecraft-cli 0.0.48**;
pre-1.0, so when a pinned id fails, look it up rather than guess.

```sh
command -v notecraft-cli || ls ~/.local/bin/notecraft-cli
notecraft-cli --version          # never --help (it can hang): `notecraft-cli` alone prints usage
```

## The notebooks folder comes first

Every call works on one notebooks folder. Without `--notebooks DIR` (or
`NOTECRAFT_NOTEBOOKS`), the CLI uses **the person's own notes in ~/Documents/NoteCraft**.
So:

- Name it on every call: `notecraft-cli tree --notebooks "$NB"`. Quote it: in zsh an
  unquoted `$N="--notebooks $DIR"` reaches the CLI as one word and `run` fails, while
  `tree` silently lists the default folder instead.
- For practice, tests and anything the user did not point at their own notes, make a
  scratch folder (`notecraft-cli sample --notebooks DIR` fills one with demo notebooks).
- Before writing into the real folder, back it up:
  `scripts/nc_session.py --backup ~/NoteCraft-backups --notebooks ~/Documents/NoteCraft`.
  The scripts refuse to write there without `--real`.

## Pick the route

| Task | Route |
|---|---|
| Build a notebook (or add sections/pages) from notes, an outline or files | `scripts/nc_build.py spec.json --notebooks DIR --author NAME` |
| Import an Obsidian vault, Joplin .jex or OneNote .one/.onepkg | `notecraft-cli import obsidian VAULT --to DIR --format cmgfm --dry-run`, then without `--dry-run` |
| Read, search, list | `scripts/nc_verify.py tree/page`, `notecraft-cli search TEXT --notebooks DIR` |
| Open To Do items, or every `#important`/`#question` line | `scripts/nc_verify.py todos [SCOPE] --open [--format md\|csv\|json]` |
| Rewrite one page, rename, move, colour, paper, lock, tasks… | `notecraft-cli run ID key=value --notebooks DIR` |
| A month or year calendar, a code block, diagram, chart or equation on a page | `run page.insert_calendar` / `page.insert_object` ([recipe](references/recipes.md#calendars-diagrams-and-equations)); a whole calendar page: a calendar template |
| Several steps, or steps that need an earlier step's path | `scripts/nc_session.py steps.json` (`"$1"` = step 1's output) |
| Export a page/section/notebook as a portable folder | `scripts/nc_session.py --export SCOPE --to FOLDER` |
| Back up / restore | `--backup FOLDER`; `backup.list`, `backup.restore`, `page.versions`, `recycle.*` |
| Look up a command | `scripts/nc_commands.py WORD…`, `--prefix page.`, `--id page.save` |

## Scripts

`S=<this skill>/scripts`; run as `python3 $S/<script>`. Standard library only, each with a
full `--help`. All take `--notebooks DIR` (else `NOTECRAFT_NOTEBOOKS`) and refuse to run
without one.

- **`nc_build.py`**: spec → notebook (created empty, no stray "New Section 1"), sections,
  groups, pages and subpages, from inline bodies, `body_file`s or templates, with colours,
  paper and attachments shown as pictures or links. Refuses an HTML page with a Markdown
  body, refuses a notebook title that exists (use `"into"`), then reads every page back
  (title, body, attachments) and runs `notebook.check`. `--dry-run` prints the plan.
- **`nc_session.py`**: one MCP session for a list of steps, `--export`, `--backup`.
- **`nc_verify.py`**: `tree [PATH] [--json]`; `page PATH` with `--title`, `--format`,
  `--contains`, `--no-placeholders`, `--author`, `--body`; `todos`; `check NOTEBOOK…`;
  `hash DIR [--against FILE]` to prove a vault or notebook was left untouched.
- **`nc_commands.py`**: filtered registry lookup; never dump `notecraft-cli commands`.

## Workflow

1. **Look first.** `nc_verify.py tree --notebooks DIR`: note the exact paths (they are
   lower-case slugs, and titles repeat as `kickoff-2`). Read a page before rewriting it.
2. **Protect what exists.** Back up a real notebooks folder before writing; hash a source
   vault/folder before importing (`nc_verify.py hash VAULT > before.sha256`).
3. **Do it** with the route above. Write page bodies in the page's format: Markdown for a
   `md` page, the inside of `<body>` for an `html` one (`tree` shows which).
4. **Read back**: `nc_verify.py page PATH --contains … --author …`, `nc_verify.py check NB`
   (0 problems), and for imports `tree` plus the counts the importer printed.
5. **Report** the notebooks folder, the paths made or changed and what the read-back showed.

## Page bodies

`page.load` prints a header line (`cmgfm page "Title" (N characters)`) before the body:
drop it (`tail -n +2`) before reusing the body, and keep the final newline, which `$(…)`
strips, or `expected_body` will not match ([recipe](references/recipes.md#rewrite-or-append-to-one-page)).
`page.save path=P body=…` replaces the editable part only: the front matter (`id`, `title`,
dates, `tags`, `authors`) or the HTML `<head>` is kept by NoteCraft, so never write those
in the body. `author=NAME` records who changed it (`authors`/`edited-by`).
Pass `expected_body=` with the text you loaded to refuse the save if someone changed the
page meanwhile. A `- [ ]` line is a To Do in Markdown; in HTML it is `&#9744;` (open) or
`&#9745;` (done) at the start of a line. Other tags are a word at the start of a line, list item or
To Do: `#important`, `#question`, `#idea`, `#remember`, followed by a space. More: [recipes.md](references/recipes.md).

## Traps that fail silently

- **Markdown saved into an HTML page is kept as literal text** (`# Title` shows as is).
  The page format is fixed at creation; check it with `tree` first.
- **`notebook.create` adds "New Section 1" with an "Untitled page"** unless `empty=true`.
- **`page.from_template` makes an untitled page at `…/untitled-page`**; `node.title` renames
  it but the folder (the path) stays. Use the path the command returned.
- **`notecraft-cli tree PATH` ignores PATH**: `run tree.read path=PATH` honours it.
- **`page.attach` only copies the file** into `assets/` (plus a `.svg` thumbnail); the page
  shows nothing until the body links it (`nc_build.py` does this).
- **An MCP session is confined to the notebooks folder since 0.0.43**: `page.attach`,
  `backup.*`, `task.create`, `notebook.open` and others are refused there. `notecraft-cli run`
  still takes them, and the scripts switch to it by themselves.
- **`export.write` has no headless route left**: `run` says "review an export before writing
  it", a session refuses it. Use `nc_session.py --export`, which copies the files
  `export.prepare` reviewed. The export is named after the notebook and also copies pages the
  scope links to. Report any page under `links_not_portable`.
- **Through MCP, `page.load` and `notebook.check` answer in JSON** where `run` prints text. The scripts accept both.

More, with fixes: [gotchas.md](references/gotchas.md).

## References

- [cli.md](references/cli.md): subcommands, flags, import options, the folder format, MCP tools.
- [commands.md](references/commands.md): the 0.0.48 command ids by task.
- [recipes.md](references/recipes.md): specs, meeting notes, to-do reports, imports, export,
  backup and restore, follow-up tasks, page styling, calendars and diagrams.
- [gotchas.md](references/gotchas.md): every trap found while building this skill.
- [security.md](references/security.md): the default folder, the live app and its control key.
