# Gramps CLI reference (6.0 and 6.1)

All calls go through `scripts/gramps.sh`, which adds `-y -q`, closes stdin, forces
English output and strips progress bars. Raw flags pass straight through.

## Contents
- [Flags](#flags)
- [Formats](#formats)
- [Tree management](#tree-management)
- [Reports](#reports)
- [Tools](#tools)
- [Exit codes and errors](#exit-codes-and-errors)

## Flags

| Flag | Meaning |
|---|---|
| `-O TREE` | open a family tree by name (or path to its directory) |
| `-C TREE` | create a new empty tree and open it; fails if the name exists |
| `-i FILE` | import a file; with `-O`/`-C` it is **added** to that tree, without them into a throwaway tree |
| `-e FILE` | export the opened tree (or the throwaway tree) to FILE |
| `-f FMT` | force the format of the preceding `-i`/`-e` when the extension is wrong |
| `-a report -p OPTS` | run a report; OPTS is `name=ID,key=value,...` |
| `-a tool -p OPTS` | run a CLI tool; OPTS is `name=ID,...` |
| `-a check` / `-a summary` | shortcuts for the check tool / the summary output |
| `-l` / `-L` / `-t` | list trees: names / details / tab-separated |
| `-r REGEX` | **remove** every tree whose name matches REGEX (no prompt under `-y`) |
| `-u` | force-unlock a tree locked by a crashed or killed Gramps |
| `-y` / `-q` | assume yes / no progress output (the wrapper always adds both) |

Several `-i` and `-e` can be chained in one call: they run in order.

Option strings in `-p` are split on commas: a value can never contain a comma, and
a path with spaces needs the whole `-p` argument quoted.

## Formats

| Extension | Import | Export | Notes |
|---|---|---|---|
| `.gramps` | yes | yes | gzipped Gramps XML; lossless, the backup format |
| `.gpkg` | yes | yes | `.gramps` plus the media files in a tar.gz |
| `.ged` | yes | yes | GEDCOM 5.5.1 (export); import also reads 5.5 and most vendor dialects |
| `.gw` | yes | yes | GeneWeb |
| `.csv` | yes | yes | Gramps' own CSV layout (people, marriages, families tables) |
| `.vcf` | yes | yes | vCard of people |
| `.vcs` | no | yes | vCalendar of birthdays/anniversaries |
| `.wft` | no | yes | Web Family Tree |
| `.grdb`, `.def` | yes | no | legacy Gramps 2.x / Pro-Gen |

GEDCOM 7 is not in core Gramps 6.0 or 6.1 (it is an addon; 6.1.0-beta2 rejects a
`VERS 7.0` header with "GEDCOM version not supported"). Import into a fresh tree to see
what a file contains; the import prints a "GEDCOM import report" line with the count
of lines it could not interpret.

Converting without keeping a tree: `gramps.sh -i in.ged -e out.gramps` (a temporary
tree is created and discarded).

## Tree management

```bash
G=scripts/gramps.sh
bash $G trees                                   # name, people, families, locked, last accessed, path
bash $G -C "Smith family" -i ~/Downloads/smith.ged   # new tree from a file
bash $G -O "Smith family" -i more.ged           # ADDS records: duplicates everything already there
bash $G backup "Smith family" ~/Backups         # timestamped .gramps, gzip-tested, people counted
bash $G -O "Smith family" -e smith.gpkg         # backup with media
bash $G -r "^Smith family$"                     # delete: only after a backup and the user's yes
bash $G -u -O "Smith family" -e x.gramps        # clear a stale lock (only when Gramps is NOT running)
```

Tree data lives in `~/Library/Application Support/gramps/grampsdb/<id>/` (SQLite
`sqlite.db`, `name.txt` holds the tree name, `lock` exists while a Gramps process
has it open). Set `GRAMPSHOME=/some/dir` to use a separate, sandboxed user directory
(`/some/dir/gramps/...`): ideal for experiments and tests.

Restoring a backup = create a new tree from it: `-C "Smith restored" -i backup.gramps`.

## Reports

Run with `bash $G report TREE NAME OUT [key=value ...]`. The format comes from OUT's
extension unless `off=` is given; the wrapper fails if Gramps complains about an
option or OUT is not written. Discover options before using a report you have not run
in this session:

```bash
bash $G options TREE NAME           # every option with a one-line description
bash $G options TREE NAME OPTION    # allowed values, e.g. ... family_group family_id
```

| Report | Centre option | Depth option | Formats |
|---|---|---|---|
| `ancestor_report` (Ahnentafel) | `pid` person | `maxgen` | txt html tex odt pdf ps rtf |
| `det_ancestor_report` (narrative ancestors) | `pid` person | `gen` | txt html tex odt pdf ps rtf |
| `descend_report` | `pid` person | `gen` | txt html tex odt pdf ps rtf |
| `det_descendant_report` (narrative descendants) | `pid` person | `gen` | txt html tex odt pdf ps rtf |
| `ancestor_chart` | `pid` person | `maxgen` | odt pdf ps svg |
| `descend_chart` | `pid` **family ID (F...)** | `maxgen` | odt pdf ps svg |
| `family_descend_chart` | `pid` **family ID (F...)** | `maxgen` | odt pdf ps svg |
| `fan_chart` | `pid` person | `maxgen` | odt pdf ps svg |
| `family_group` (family group sheet) | `family_id` family; `recursive=True` for descendants' families | `generations` | txt html tex odt pdf ps rtf |
| `indiv_complete` (complete individual) | `pid` + `filter` | — | txt html tex odt pdf ps rtf |
| `kinship_report` | `pid` person | `maxascend`, `maxdescend` | txt html tex odt pdf ps rtf |
| `endofline_report` (brick walls) | `pid` person | — | txt html tex odt pdf ps rtf |
| `number_of_ancestors` | `pid` person | — | txt html tex odt pdf ps rtf |
| `rel_graph` (relationship graph) | `pid` + `filter` | — | pdf gvpdf ps svg svgz jpg gif png dot |
| `hourglass_graph` | `pid` person | `maxascend`, `maxdescend` | as `rel_graph` |
| `familylines_graph` | `gidlist` (people of interest) | — | as `rel_graph` |
| `statistics_chart`, `timeline` | `pid` + `filter` | — | odt pdf ps svg |
| `birthday_report`, `calendar` | `pid` + `filter`, `year` | — | text / chart formats |
| `place_report` | `places` (place IDs) + `filter` | — | txt html tex odt pdf ps rtf |
| `records`, `summary`, `tag_report` (`tag`), `notelinkreport` | — | — | txt html tex odt pdf ps rtf |
| `navwebpage` (narrated website) | `pid` + `filter` | — | OUT is a directory; open `index.html` |
| `WebCal` (web calendar) | `pid` + `filter` | — | OUT is a directory |

`filter` is a **number whose meaning differs per report** (for `indiv_complete` 0 is
the centre person alone and 1 the entire tree; for `navwebpage` 0 is the entire
tree). Always read `options TREE NAME filter` before setting it. Saved custom filters
appear in the same list.

Common options worth knowing:

| Option | Values |
|---|---|
| `living_people` | `99` include all, `2` full names only, `1` given names replaced, `3` complete names replaced, `0` exclude. Use 0–3 for anything that leaves the user's machine. |
| `years_past_death` | treat people dead fewer than N years ago as living |
| `incl_private` | `False` to drop records marked private |
| `trans` | report language, e.g. `hu`, `de`, `en` (`options TREE NAME trans` lists them) |
| `name_format`, `date_format` | numeric choices; see `options` |
| `papers`, `papero` | paper size name (`A4`, `Letter`), orientation `0` portrait / `1` landscape |
| `style` | document style name, `default` |
| `inc_id` | include Gramps IDs in the text |

Graph reports need Graphviz, which the macOS app bundles. A large `rel_graph` of a
whole tree can take minutes; restrict it with `filter`.

## Tools

`bash $G -O TREE -a tool -p name=ID` — CLI-capable tools in 6.0 and 6.1:

| ID | What it does | Writes? |
|---|---|---|
| `verify` | sanity checks: old age without death, implausible parent ages, disconnected people, same-surname spouses, unordered families… prints `W:` lines | no |
| `check` | Check and Repair: fixes broken references, empty families, missing media references | **yes** |
| `rebuild`, `rebuild_refmap`, `rebuild_genstats` | rebuild secondary indexes / reference maps / gender statistics | yes (index only) |
| `reorder_ids` | renumber Gramps IDs to a contiguous sequence | **yes, every ID changes** |
| `chtype` | rename an event type: `fromtype=...,totype=...` | yes |
| `evname` | fill empty event descriptions ("Birth of …") | yes |

`verify` thresholds are options (`oldage`, `yngmar`, `oldmom`, `yngdad`, `olddad`,
`lngwdw`, …; see `-p name=verify,show=all`). Back up before any writing tool.

Everything else in the GUI Tools menu (Find Possible Duplicate People, Merge
Citations, Remove Unused Objects, Find database loop, Not Related, Edit Database
Owner, Media Manager, Extract Information from Names, Fix Capitalization…) is
GUI-only. Do those through the Python API (references/python-api.md) or the app.

## Exit codes and errors

- exit 1: tree missing (`Input Family Tree "X" does not exist`), tree locked
  (`Database is locked, cannot open it!  Info: Locked by …`), input file missing,
  `-C` on an existing name.
- exit 0 even when a report or tool **failed**: unknown options are only warned
  about (`Ignoring unknown option`), a wrong centre ID prints `… is not in the
  Database` / `Failed to write report`. `gramps.sh report` turns these into exit 1;
  for raw calls, check the output file yourself.
- Python exceptions inside a tool are logged, not raised; `run_script.sh` surfaces
  them and exits 1.
