# Recipes

`S=<skill>/scripts`, `NB=` the notebooks folder. Quote `"$NB"` everywhere.

## Notes, an outline or files → a notebook

Write a spec (see `nc_build.py --help`) with one `page` per note. Markdown notes become
`cmgfm` pages via `body_file`; keep `"format": "cmgfm"` on the notebook so pages without
a file match.

```json
{"notebook": "Client Acme", "format": "cmgfm", "color": "orange",
 "children": [
  {"section": "Meetings", "children": [
    {"page": "2027-01-12 Kickoff", "body_file": "notes/kickoff.md", "attach": ["notes/whiteboard.jpg"]},
    {"page": "Next meeting", "template": "builtin:meeting-notes"}]},
  {"section": "Tasks", "children": [
    {"page": "Open items", "body": "- [ ] Send the quote\n- [ ] Book the site visit\n"}]}]}
```

```sh
python3 $S/nc_build.py spec.json --notebooks "$NB" --author "Claude" --dry-run
python3 $S/nc_build.py spec.json --notebooks "$NB" --author "Claude"
```

To add to an existing notebook or section: `{"into": "client-acme/meetings", "children": [...]}`.
For many Markdown files, generate the spec with a few lines of Python (one page per file,
title from the first `# ` heading or the file name) rather than by hand.

## Rewrite or append to one page

```sh
python3 $S/nc_verify.py page client-acme/tasks/open-items --notebooks "$NB" --body > /dev/null
OLD=$(notecraft-cli run page.load path=client-acme/tasks/open-items --notebooks "$NB" | tail -n +2; printf x)
OLD=${OLD%$'\n'x}          # $(…) alone would strip the body's own final newline
NEW="$OLD- [ ] Call back on Friday
"
notecraft-cli run page.save path=client-acme/tasks/open-items body="$NEW" \
  expected_body="$OLD" author="Claude" --notebooks "$NB"
```

`page.load` prints a header line first: drop it (`tail -n +2`) before reusing the body.
For HTML pages the body is the inside of `<body>`; append `<p>…</p>`, not Markdown.

## To-do and tag reports

```sh
python3 $S/nc_verify.py todos --open --notebooks "$NB"                    # every open To Do, grouped by page
python3 $S/nc_verify.py todos client-acme --open --format csv --notebooks "$NB" > open.csv
python3 $S/nc_verify.py todos --tag important --notebooks "$NB"           # #important lines
notecraft-cli run search.query q="invoice" limit=100 scope=client-acme --notebooks "$NB"
```

Tick an item by saving the page with `- [x]` in place of `- [ ]` (HTML: `&#9745;` for
`&#9744;`), then re-run `todos --open` to show it is gone.

## Import Obsidian / Joplin / OneNote

```sh
python3 $S/nc_verify.py hash ~/Vault > /tmp/vault.sha256
notecraft-cli import obsidian ~/Vault --to "$NB" --format cmgfm --dry-run
notecraft-cli import obsidian ~/Vault --to "$NB" --format cmgfm --notebook "Vault"
python3 $S/nc_verify.py tree vault --notebooks "$NB"
python3 $S/nc_verify.py check vault --notebooks "$NB"
python3 $S/nc_verify.py hash ~/Vault --against /tmp/vault.sha256         # untouched
```

Joplin: `import joplin export.jex`; OneNote: `import onenote ~/OneNoteExport` (`.one`
files or a `.onepkg`). Compare `pages:` with the number of notes in the source.

## Export, back up, restore

```sh
python3 $S/nc_session.py --export client-acme --to ~/Desktop/exports --notebooks "$NB"
python3 $S/nc_session.py --backup ~/NoteCraft-backups --notebook client-acme --keep 5 --notebooks "$NB"
notecraft-cli run backup.restore backup=/path/from/backup.list node=meetings/old-page --notebooks "$NB"
notecraft-cli run recycle.list notebook=client-acme --notebooks "$NB"
notecraft-cli run recycle.restore notebook=client-acme id=ID --notebooks "$NB"
notecraft-cli run page.versions path=P --notebooks "$NB"; notecraft-cli run page.version.restore path=P id=ID --notebooks "$NB"
```

An export is a self-contained copy of the folders, readable without NoteCraft; it never
overwrites. It lands in `FOLDER/<notebook>-export/<notebook>/<scope path>` (named after the
notebook even when the scope is a section) and also copies every page the scope links
to, so a section export can hold pages from other sections: the JSON's `pages` counts
them. `links_not_portable` lists pages whose `notecraft:` or absolute links won't work in the copy. Report the exported folder and that count, not just the section's own pages. `backup.restore` of one node needs the
source notebook open in the same notebooks folder; otherwise restore the whole backup
(omit `node`) as a new notebook.

## Follow-up tasks (.ics)

```sh
notecraft-cli run task.create path=client-acme/tasks/open-items title="Send the quote" \
  due=2027-01-20 folder="$HOME/Desktop/tasks" --notebooks "$NB"
```

Writes `Send the quote.ics` (a VTODO with a `notecraft:` link back to the page); a second
one with the same title becomes `Send the quote-2.ics`. Calendar and Reminders import it.

## Look of a page or section

```sh
notecraft-cli run node.color path=client-acme/meetings color=teal --notebooks "$NB"
notecraft-cli run page.paper path=P paper=college color=yellow rules=blue --notebooks "$NB"
notecraft-cli run page.paper_size path=P size="a4 portrait 20,20,20,20" --notebooks "$NB"
notecraft-cli run section.set_template path=client-acme/meetings template=builtin:meeting-notes --notebooks "$NB"
notecraft-cli run page.read_only path=P locked=true --notebooks "$NB"
```

## Calendars, diagrams and equations

```sh
notecraft-cli run page.insert_calendar path=P kind=month year=2027 month=2 week_start=1 --notebooks "$NB"
notecraft-cli run page.insert_calendar path=P kind=year year=2027 style=meadow size=small --notebooks "$NB"
notecraft-cli run page.from_template parent=client-acme/tasks template=builtin:fiscal-year year=2027 --notebooks "$NB"
notecraft-cli run page.insert_object path=P kind=flowchart --notebooks "$NB"
```

New in 0.0.46. A calendar is an ordinary table (`week_start=1` is Monday; `first_month=7` makes a
July to June year), so days can be edited with `page.save`. Both insert commands print the block
number they used and append to the end unless `after=N` is given (blocks count from 0).

In an `nc_build.py` spec, a calendar page takes its month from `template_options`:

```json
{"page": "February", "template": "builtin:monthly-calendar",
 "template_options": {"year": 2027, "month": 2, "week_start": 1}}
```

`page.insert_object` inserts a sample to edit. When you already have the content, write it in the
body: a ```` ```mermaid ```` block for a diagram and `$$ … $$` for an equation in a Markdown
page, `<pre class="diagram">…</pre>` in an HTML one.
