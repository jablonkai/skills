# NoteCraft 0.0.48 commands by task

Pinned ids; check params with `nc_commands.py --id ID`. Paths are relative to the
notebooks folder (absolute paths work too).

| Task | Ids |
|---|---|
| Create | `notebook.create {name, format?, empty?, folder?}`, `node.create {parent, kind: section-group\|section\|page, title, format?}` |
| Read | `tree.read {path?}`, `page.load {path}`, `search.query {q, limit?, scope?}`, `tags.find {scope?, page?, tag?, unchecked?, limit?}`, `authors.list`, `authors.find {author?}` |
| Write | `page.save {path, body, expected_body?, author?}`, `node.title {path, title}`, `alt.set {path, picture, text}` |
| Insert (new in 0.0.46) | `page.insert_calendar {path, kind: month\|year, year?, month?, first_month?, week_start?, style?, size?, after?}`, `page.insert_object {path, kind: code\|flowchart\|sequence\|state\|class\|entity\|gantt\|mindmap\|pie\|sankey\|equation, after?}` |
| Arrange | `node.move {path, to}`, `node.copy`, `node.place {path, to, before?}`, `node.move_up`/`move_down`, `node.demote`/`promote` (subpages), `node.renumber`, `section.merge {path, into}` |
| Look | `node.color {path, color}`, `page.paper {path, paper?, color?, rules?}`, `page.paper_size`, `page.columns`, `page.justify`, `page.containers`, `page.box_background {path, box, paper?, color?}` (new in 0.0.46), `page.direction`, `page.read_only {path, locked?}` |
| Templates | `page.templates`, `page.from_template {parent, template}` (calendars also take `year, month, first_month, week_start, style, layout, size`), `page.save_template {path, name}`, `page.remove_template`, `section.set_template {path, template?}` |
| Files | `page.attach {path, source}`, `page.detach {path, name}`, `ocr.refresh`, `ocr.text` (need the `ocr_models` setting) |
| Delete & undo | `node.delete {path, disposition?}`, `recycle.list/restore/purge {notebook, id}`, `page.versions`, `page.version.restore {path, id}` |
| Backup | `backup.now {folder?, notebook?, keep?}`, `backup.list {folder?, notebook?}`, `backup.restore {backup, node?}` |
| Export | `export.prepare {path}` (review); `export.write {folder}` works only in the app window, so use `nc_session.py --export`; `export.cancel` |
| Notebooks | `notebook.open {path}` (a folder elsewhere, or an empty folder to initialize), `notebook.close`, `notebook.check`, `open.page`, `cloud.folders`, `tree.refresh` |
| Tasks & calendar | `task.create {path, title, folder, due?, notes?, link?}` → `.ics` VTODO; `calendar.events {file, day?}` |
| Settings | `settings.default_format.get/set`, `settings.date_time_formats.set`, `ribbon.layout`, `ink.*` |
| Window / voice only | `window.new`, `window.quick-note`, `page.load` in a window, `voice.*`, `page.transcript`, `search.spoken` |

Colours: purple, blue, teal, green, yellow, orange, red, magenta, gray, none.
Paper: none, narrow, college, standard, wide, grid-small/medium/large/huge,
dots-small/medium/large/triangle, craft-lines, craft-grid.
Built-in templates (`page.templates`): `builtin:meeting-notes`, `project-overview`,
`lecture-notes`, `study-guide`, `to-do-list`, `weekly-planner`, `college-ruled`, `grid`,
calendars (new in 0.0.46: `monthly-calendar`, `monthly-notes`, `yearly-calendar`,
`yearly-grid`, `quarterly-calendar`, `fiscal-year`),
and decorative pages (`pale-yellow-page`, `mint-page`, `leaves-page`, …).
Tag ids for `tags.find tag=`: `todo`, `important`, `question`, `idea`, `remember`, and
custom tags from the settings.
