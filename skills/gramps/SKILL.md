---
name: gramps
description: 'Work with Gramps genealogy family trees headless on macOS through the Gramps CLI and its Python API: import GEDCOM or Gramps XML into a tree, convert formats, back up and restore; run any Gramps report (ancestor and descendant reports and charts, family group sheets, fan charts, relationship graphs, narrated website) to PDF/ODT/HTML/SVG/PNG; query people, ancestors, descendants and how two people are related; audit data quality and find duplicates; add or bulk-edit people, families, events, places and sources with backup, dry run and read-back; merge duplicates; export a subset without living people to share. Use for "import this GEDCOM into Gramps", "ancestor chart PDF for my grandfather", "how are these two related", "who has no birth date", "add my great-grandparents", "export my tree without living people", family tree, genealogy, .gramps, .ged. Not for online genealogy sites (FamilySearch, Ancestry, MyHeritage) or DNA analysis.'
summary: "work with Gramps family trees headless — GEDCOM/Gramps XML import, export and backup, every Gramps report as PDF/ODT/HTML/SVG/PNG, ancestor, descendant and relationship queries, data-quality audits, people and family edits with dry run and read-back, duplicate merges, and privacy-filtered exports without living people"
category: research
compatibility: "Built for Gramps 6.1.0-beta2 (macOS app bundle, embedded Python 3.14, SQLite backend) on macOS; earlier verified on 6.0.8, and run_script.sh installs its plugin for whichever 6.x is installed."
risk: medium
tags:
  - gramps
  - genealogy
  - family-tree
  - gedcom
  - ancestry
  - reports
license: GPL-3.0-only
metadata:
  version: "1.0.2"
  author: "Tamás Jablonkai"
---

# Gramps

Gramps is driven two ways, both headless and both one short process per call:

- **The Gramps CLI** through `scripts/gramps.sh`: tree management, import, export,
  backups, reports, and the built-in tools.
- **The Gramps Python API** through `scripts/run_script.sh TREE script.py [args]`:
  it installs a tiny CLI tool plugin (`pyscript`) into the Gramps user directory and
  runs your script *inside* the app's own Python, with the open tree as `db`. The
  app bundle has no standalone interpreter, and system Python cannot import Gramps,
  so this is the only way to the API. Queries, edits, merges and filtered exports
  all go this way.

Verified against **Gramps 6.1.0-beta2** (macOS app bundle) on macOS, earlier against 6.0.8.

- [references/cli.md](references/cli.md): flags, file formats, tree management,
  every report with its centre option and formats, tools, exit-code traps. **Read it
  before any report or tool not shown below.**
- [references/python-api.md](references/python-api.md): object model, reading,
  dates, filters, relationships, **tested write patterns** (people, families,
  places, sources, notes), dry run, merges, privacy proxies. **Read it before
  writing any script that edits the tree.**

## 1. Check first

```bash
G=scripts/gramps.sh             # paths are relative to this skill's directory
R=scripts/run_script.sh
Q=scripts/gramps_query.py
bash $G check                   # Gramps version, user directory, family trees (people, locked?)
```

If Gramps is missing, ask before installing it (`brew install --cask gramps`).
The family tree is named by its **tree name** (`-O "Smith family"`), not a file.
When the user names a `.ged` or `.gramps` file instead, it is not a tree yet: import
it (section 3) or convert it without creating one.

A tree shown as `Locked? True` is open in the Gramps app (or a crashed run left a
lock). The CLI cannot open it: ask the user to close the tree in the app. Use `-u`
(force unlock) only when no Gramps process is running (`pgrep -fl Gramps.app`).

## 2. Pick the route

| Task | Use |
|---|---|
| List trees, create a tree from a file, convert formats, back up, delete | `gramps.sh` (section 3) |
| Any report or chart | `gramps.sh report` (section 4) |
| Summary, find a person, person details, ancestors, descendants, relationship, surnames, events by type/place/year | `run_script.sh TREE gramps_query.py ...` (section 5) |
| Data-quality audit | `gramps_query.py quality` + the `verify` tool (section 6) |
| Add or change people, families, events, places, sources, notes; bulk fixes; merges | your own script through `run_script.sh` (section 7) |
| Share a subset, or a copy without living people / private records | `export_filtered.py` (section 8) |

## 3. Trees, import, export, backup

```bash
bash $G trees
bash $G -C "Kovács family" -i ~/Downloads/kovacs.ged     # new tree from a file
bash $G -i in.ged -e out.gramps                           # convert, no tree kept
bash $G -O "Kovács family" -e ~/Desktop/kovacs.ged        # whole-tree export (living people included!)
bash $G backup "Kovács family" [DIR]                      # timestamped .gramps, verified
```

- `-O TREE -i file` **adds** the file's records to the tree: nothing is matched or
  merged, so importing the same GEDCOM twice duplicates everyone. To refresh a tree
  from a new file, import into a new tree instead.
- Formats come from the extension: `.gramps` (lossless, the backup format), `.gpkg`
  (with media), `.ged`, `.gw`, `.csv`, `.vcf`; full table in references/cli.md.
- After an import, read the counts back (`bash $G trees` or `gramps_query.py summary`)
  and report the GEDCOM import report line Gramps prints.
- `-r REGEX` deletes trees immediately (the wrapper passes `-y`). Run it only after a
  backup and the user's explicit yes, with an anchored regex (`^Name$`).

## 4. Reports

```bash
bash $G options TREE ancestor_report             # option list
bash $G options TREE ancestor_report pid         # allowed values of one option
bash $G report TREE ancestor_report ~/Desktop/anc.pdf pid=I0044 maxgen=5
bash $G report TREE fan_chart ~/Desktop/fan.svg pid=I0044 maxgen=6
bash $G report TREE family_group ~/Desktop/fg.pdf family_id=F0017
bash $G report TREE rel_graph ~/Desktop/rel.png pid=I0044 filter=...
bash $G report TREE navwebpage ~/Sites/family pid=I0044 living_people=0
```

The format comes from the output extension. `report` fails (exit 1) when Gramps
ignores an option, cannot find the centre person, or writes nothing: Gramps itself
exits 0 in all three cases. Look up the person's Gramps ID first
(`gramps_query.py find`); never guess it. Gramps 6.1 gives new and GEDCOM-imported
records five-digit IDs (`I00001`, `F00001`), while trees from older files keep theirs
(`I0044`).

Traps: `descend_chart` and `family_descend_chart` take a **family** ID in `pid`;
`family_group` takes `family_id`; the meaning of `filter=N` differs per report
(read `options TREE NAME filter`). For anything that leaves the user's machine (a
website, a PDF to relatives), set `living_people=0` (exclude) or `1`–`3`
(anonymise) and `incl_private=False`, and say so.

Check the result: the file exists with a plausible size, and for PDF or text output
read a page back (`pdftotext -l 1 out.pdf - | head`) to confirm the right person
is in it.

## 5. Queries

```bash
bash $R TREE $Q summary                      # counts, year range, gender split, home person
bash $R TREE $Q find "kovacs janos"          # accent- and case-insensitive, all words must match
bash $R TREE $Q person I0044                 # events, parents, spouses, children, notes
bash $R TREE $Q ancestors I0044 --gens 5     # Ahnentafel numbers (father 2n, mother 2n+1)
bash $R TREE $Q descendants I0044 --gens 3   # d'Aboville-style numbers 1.2.1
bash $R TREE $Q relationship I0010 I0642     # what the second is to the first + common ancestors
bash $R TREE $Q surnames --limit 30
bash $R TREE $Q events --type Birth --place Budapest --from 1850 --to 1900
```

All output is JSON (`--out file.json` writes it to a file). When a name matches more
than one person, show the candidates with birth and death years and ask which one,
rather than picking.

`ancestors` adds `parent_link` to anyone tied to their parents by something other
than birth (adopted, stepchild, foster, custom). Mention it in the answer: an
adoptive line is not a blood line, and the user may want it marked or left out.

## 6. Data quality

```bash
bash $R TREE $Q quality --limit 50           # counts + examples per issue type
bash $G -O TREE -a tool -p name=verify       # Gramps' own checks, "W: ..." lines
```

`quality` reports unknown gender, no birth year, disconnected people, death before
birth, age over 105, implausible parent ages (<13 or >70 at the child's birth), a
parent who died before the child's birth, non-birth parent links, events with
neither date nor place, and possible duplicates (same normalised name, birth years
within 2). When you answer any question about people, mention issues you notice in
their records (a parent's death before the child's birth is usually a typo). Possible duplicates are only candidates: compare them with
`person` before proposing a merge.

`check` (Check and Repair) **writes** to the tree: back up first and tell the user.

## 7. Editing the tree

Every edit follows the same order, because a family tree is years of someone's
research and Gramps' CLI has no undo:

1. **Back up**: `bash $G backup TREE` and report the file path.
2. **Look up IDs**: find every existing person the change touches; ask when a match
   is ambiguous.
3. **Write the script** from the tested patterns in references/python-api.md:
   one `DbTxn`, both sides of every link (family ↔ parents, family ↔ child), dates
   parsed with `make_date` (rejects unparseable text such as `1850.03.02`, which you
   convert to ISO first).
4. **Dry run**: run it without `--apply`; the transaction is rolled back. Show the
   user what will change. For a large or destructive change, wait for their yes.
5. **Apply**: run with `--apply`.
6. **Read back**: `gramps_query.py person ID` for new or changed people (and
   `relationship` to prove new links), before/after counts for bulk edits. Report the
   new Gramps IDs from the real run (the dry run burns IDs, so they differ).

Save edit scripts next to the backup or in a scratch folder, not inside the skill.

Merging duplicates uses `MergePersonQuery` (references/python-api.md): only
confirmed pairs, one at a time, after a backup.

## 8. Sharing a subset or a privacy-safe copy

`-e` always exports everything, living people and private records included. To
share, use the filtered exporter:

```bash
bash $R TREE scripts/export_filtered.py ~/Desktop/for-cousins.ged \
  --people ancestors:I0044 descendants:I0044 --living exclude
```

Person sets (union): `ancestors:ID`, `descendants:ID`, `descendant-families:ID`,
`related:ID`, `ids:I1+I2`, `custom:"Saved filter"`. `--living`
`exclude|surname|replace|fullname|include` (default `exclude`); private records are
dropped unless `--keep-private`.

Two privacy details it handles that plain Gramps does not:

- **"About" dates.** Gramps' default treats `abt 1885` as anywhere in 1835–1935,
  so an ancestor born "about 1885" with no death record counts as possibly alive
  and gets dropped. The script judges with a 10-year window (`--about-range`, in
  memory only, never saved to the user's settings).
- **Names in event descriptions.** Gramps writes descriptions like "Marriage of
  Page, Vernett and Norman, Dorothy". The script blanks, in the export only, every
  description that names a withheld or anonymised living person.
- **The GEDCOM header** would otherwise carry the full local path (with the
  user's account name); only the file name is kept.

Its JSON lists `living_withheld` (id, name, birth). Read it: if someone obviously
dead is in it, a missing death record is the cause. Tell the user rather than
overriding it silently. Notes and source text are exported unchanged, so check them
when the tree has notes about living people. Report the counts written, how many
living people were withheld, and how many descriptions were blanked.

## 9. Sandbox and tests

`GRAMPSHOME=/some/dir` gives every command a separate Gramps user directory
(`/some/dir/gramps/`): the user's own trees are not visible and cannot be touched.
Use it to try something risky on a copy:

```bash
export GRAMPSHOME=$(mktemp -d)
bash $G -C Copy -i ~/Documents/Gramps\ backups/Kovacs-20261214-101500.gramps
```

The Gramps example tree ships with the app:
`/Applications/Gramps.app/Contents/Resources/share/doc/gramps/example/gramps/example.gramps`
(2157 people; home person `I0044`), and `.../example/gedcom/sample.ged` (42 people).
