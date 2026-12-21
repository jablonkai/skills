# Gramps Python API inside run_script.sh (6.0 and 6.1)

A script run by `scripts/run_script.sh TREE script.py [args]` executes inside the
Gramps app's own Python (3.14 in 6.1, 3.13 in 6.0) with these globals: `db` (the open tree), `dbstate`,
and `user` (a quiet CLI `User` for APIs that want one). `sys.argv[1:]` holds the
arguments. An uncaught exception makes run_script.sh print a traceback and exit 1.
Every snippet below was run against Gramps 6.0.8 and again against 6.1.0-beta2.

## Contents
- [Object model](#object-model)
- [Reading](#reading)
- [Display helpers](#display-helpers)
- [Dates](#dates)
- [Filters](#filters)
- [Relationships](#relationships)
- [Writing](#writing)
- [Dry run](#dry-run)
- [Merging duplicates](#merging-duplicates)
- [Privacy proxies](#privacy-proxies)
- [Fast read-only SQL](#fast-read-only-sql)
- [API traps](#api-traps)

## Object model

Primary objects are linked by **handles** (internal keys); users see **Gramps IDs**
(`I0044` person, `F0017` family, `E…` event, `P…` place, `S…` source, `C…`
citation, `N…` note, `O…` media, `R…` repository).

- `Person` — names (`get_primary_name()`, `get_alternate_names()`), gender,
  `get_event_ref_list()`, `get_family_handle_list()` (families where they are a
  parent/spouse), `get_parent_family_handle_list()`, `get_main_parents_family_handle()`.
- `Family` — `get_father_handle()`, `get_mother_handle()`, `get_child_ref_list()`
  (`ChildRef.ref` is the child's handle), `get_event_ref_list()`, `get_relationship()`.
- `Event` — type (`EventType.BIRTH`, `DEATH`, `MARRIAGE`, `BAPTISM`, `BURIAL`, …),
  `get_date_object()`, `get_place_handle()`, `get_description()`.
- `Place` — hierarchy through `PlaceRef`s to enclosing places (city → county → country).
- `Source` → `Citation` (page/volume) → cited by people, events, families, names.
- `Note`, `Media`, `Repository`, `Tag`.

The **links are stored on both sides**: a family lists its children *and* each child
lists the family in its parent-family list; same for spouses. Writing one side only
leaves a broken tree that the `check` tool later "repairs".

## Reading

```python
p = db.get_person_from_gramps_id("I0044")       # None if missing
fam = db.get_family_from_handle(h)
for person in db.iter_people(): ...             # also iter_families, iter_events, iter_places, ...
db.get_number_of_people()
db.get_default_person()                         # the home person
ev = db.get_event_from_handle(ref.ref)          # from an EventRef
for cls, h in db.find_backlink_handles(event.handle, ["Person"]): ...   # who uses this event
```

Shortcuts in `gramps.gen.utils.db`: `get_birth_or_fallback(db, person)` (baptism or
christening when there is no birth), `get_death_or_fallback(db, person)`.
`gramps.gen.utils.alive.probably_alive(person, db)` applies Gramps' living rules.

## Display helpers

```python
from gramps.gen.display.name import displayer as name_displayer
from gramps.gen.display.place import displayer as place_displayer
from gramps.gen.datehandler import get_date, displayer as date_displayer

name_displayer.display(person)                  # "Surname, Given Suffix"
name_displayer.display_name(name_obj)
place_displayer.display_event(db, event)        # "Budapest, Magyarország"
get_date(event)                                 # "1855-06-21", "about 1850", ""
```

## Dates

```python
from gramps.gen.lib import Date
from gramps.gen.datehandler import parser
d = Date(); parser.set_date(d, "abt 1850")
d.get_year(); d.get_modifier(); d.is_valid()
```

The parser runs in English because the wrapper forces an English locale. It accepts
ISO `1850-03-02`, `2 March 1850`, `abt 1850`, `bef 1900`, `aft 1900`,
`between 1850 and 1855`, `from 1850 to 1855`, `est 1820`, `calc 1820`. Hungarian
dotted dates (`1850.03.02`) and month names in other languages do **not** parse: the
result has modifier `Date.MOD_TEXTONLY` (6) and year 0. Convert them to ISO first,
and reject any date that comes back as text-only rather than storing it.

## Filters

```python
from gramps.gen.filters import GenericFilterFactory, rules
f = GenericFilterFactory("Person")()
f.add_rule(rules.person.IsAncestorOf(["I0044", "1"]))        # "1" = include the person
f.add_rule(rules.person.IsDescendantOf(["I0044", "1"]))
f.set_logical_op("or")                                        # and | or | one
handles = f.apply(db, db.iter_person_handles())
```

Useful rules: `IsAncestorOf`, `IsDescendantOf`, `IsDescendantFamilyOf`,
`HasCommonAncestorWith([id])`, `HasIdOf([id])`, `HasNameOf`, `HasBirth`,
`HasDeath`, `IsMale`, `IsFemale`, `HasUnknownGender`, `Disconnected`,
`MatchesFilter([saved filter name])`. Arguments are always a list of strings.
Saved custom filters live in `~/Library/Application Support/gramps/gramps6N/custom_filters.xml`
(`gramps60`, `gramps61`, … after the installed version)
(`gramps.gen.filters.CustomFilters.get_filters("Person")`).

## Relationships

```python
from gramps.gen.relationship import get_relationship_calculator
calc = get_relationship_calculator()             # English, because of the forced locale
calc.get_one_relationship(db, a, b)              # what b is to a: "first cousin", "wife", ""
texts, commons = calc.get_all_relationships(db, a, b)   # every path + common-ancestor handles
```

## Writing

All writes go inside one `DbTxn`. If the block raises, the whole transaction is
rolled back; when it ends normally, it is committed. `add_*` assigns the next free
Gramps ID; `commit_*` saves changes to an object that already exists.

```python
from gramps.gen.db import DbTxn
from gramps.gen.lib import (Person, Name, Surname, Event, EventType, EventRef, Family,
    FamilyRelType, ChildRef, Place, PlaceName, PlaceType, PlaceRef, Source, Citation,
    Note, NoteType, Date)
from gramps.gen.datehandler import parser

def make_date(text):
    d = Date(); parser.set_date(d, text)
    if d.get_modifier() == Date.MOD_TEXTONLY:
        raise ValueError(f"unparseable date {text!r}")
    return d

def add_place(trans, name, ptype, parent=None):
    pl = Place(); pl.set_name(PlaceName(value=name)); pl.set_type(PlaceType(ptype))
    if parent:
        r = PlaceRef(); r.ref = parent.handle; pl.add_placeref(r)
    db.add_place(pl, trans); return pl

def add_event(trans, etype, date=None, place=None, desc=""):
    e = Event(); e.set_type(etype)
    if date: e.set_date_object(make_date(date))
    if place: e.set_place_handle(place.handle)
    e.set_description(desc); db.add_event(e, trans)
    r = EventRef(); r.ref = e.handle
    return e, r

def add_person(trans, first, surname, gender, birth=None, place=None):
    p = Person(); p.set_gender(gender)                      # Person.MALE / FEMALE / UNKNOWN
    n = Name(); n.set_first_name(first)
    s = Surname(); s.set_surname(surname); s.set_primary(True); n.add_surname(s)
    p.set_primary_name(n)
    if birth:
        e, r = add_event(trans, EventType.BIRTH, birth, place)
        p.add_event_ref(r); p.set_birth_ref(r)              # set_birth_ref takes the EventRef
    db.add_person(p, trans); return p

with DbTxn("Add Kovács family", db) as trans:
    hu = add_place(trans, "Magyarország", PlaceType.COUNTRY)
    bp = add_place(trans, "Budapest", PlaceType.CITY, hu)
    dad = add_person(trans, "János", "Kovács", Person.MALE, "abt 1880", bp)
    mom = add_person(trans, "Mária", "Nagy", Person.FEMALE, "1885-02-11", bp)
    kid = add_person(trans, "Péter", "Kovács", Person.MALE, "1910-05-01", bp)

    fam = Family()
    fam.set_father_handle(dad.handle); fam.set_mother_handle(mom.handle)
    fam.set_relationship(FamilyRelType(FamilyRelType.MARRIED))
    _, mref = add_event(trans, EventType.MARRIAGE, "1908", bp); fam.add_event_ref(mref)
    cref = ChildRef(); cref.ref = kid.handle; fam.add_child_ref(cref)

    src = Source(); src.set_title("Budapest civil registers"); db.add_source(src, trans)
    cit = Citation(); cit.set_reference_handle(src.handle); cit.set_page("1910/123")
    db.add_citation(cit, trans)
    note = Note(); note.set("Born at home."); note.set_type(NoteType.PERSON)
    db.add_note(note, trans)
    kid.add_citation(cit.handle); kid.add_note(note.handle)

    db.add_family(fam, trans)
    for parent in (dad, mom):                               # back-links, both sides
        parent.add_family_handle(fam.handle); db.commit_person(parent, trans)
    kid.add_parent_family_handle(fam.handle); db.commit_person(kid, trans)
```

Linking an **existing** child to existing parents: fetch the family (or create it as
above with the existing parent handles), `fam.add_child_ref(...)`,
`db.commit_family(fam, trans)`, `child.add_parent_family_handle(fam.handle)`,
`db.commit_person(child, trans)`.

Bulk edits follow the same shape: iterate, change, `db.commit_event(e, trans)` /
`commit_person` / `commit_place` …, all inside one `DbTxn`, and count what changed.
For thousands of objects pass `batch=True` to `DbTxn`; a batch transaction cannot be
undone from the GUI's Undo, so the backup is the only way back.

Read every change back afterwards (`gramps_query.py person ID`, or a query of the
objects you touched) and report the before/after counts.

## Dry run

Run the full change inside the transaction, print what it would do, then raise to
roll it back. Only the real run (`--apply`) lets the block finish:

```python
import sys
APPLY = "--apply" in sys.argv
class DryRun(Exception): pass
try:
    with DbTxn("Fix dates", db) as trans:
        ...                                   # make the changes, print each one
        if not APPLY:
            raise DryRun
except DryRun:
    print("dry run: rolled back")
```

A rolled-back run still consumes the Gramps ID numbers it allocated, so the real
run's new IDs come out higher than the dry run printed. Report the IDs from the
real run.

## Merging duplicates

```python
from gramps.gen.merge import MergePersonQuery      # also MergeFamilyQuery, MergePlaceQuery,
keep = db.get_person_from_gramps_id("I0100")       # MergeSourceQuery, MergeEventQuery, ...
gone = db.get_person_from_gramps_id("I0200")
MergePersonQuery(db, keep, gone).execute()          # opens its own transaction
```

The kept person ("phoenix") absorbs the other's names (as alternate names), events,
families, citations and notes; the other is deleted and its ID is gone. Merge only
pairs the user confirmed, one pair at a time, after a backup. When both people are
parents in different families with the same spouse, also merge those families
(`MergeFamilyQuery`).

## Privacy proxies

`gramps.gen.proxy`: `PrivateProxyDb(db)` hides private records,
`LivingProxyDb(db, mode, years_after_death=N)` hides or anonymises living people
(`MODE_EXCLUDE_ALL`, `MODE_INCLUDE_LAST_NAME_ONLY`, `MODE_INCLUDE_FULL_NAME_ONLY`,
`MODE_REPLACE_COMPLETE_NAME`), `FilterProxyDb(db, person_filter)` keeps a person
set, `ReferencedBySelectionProxyDb(db, all_people=True)` drops records nobody kept
references. `scripts/export_filtered.py` chains them and calls the exporter; reuse
it rather than rebuilding the chain.

## Fast read-only SQL

Gramps 6 stores each object as JSON in SQLite: `grampsdb/<id>/sqlite.db`, tables
`person`, `family`, `event`, `place`, `source`, `citation`, `note`, `media`,
`repository`, `tag`, `reference`, column `json_data`. For a quick count while the
API is unavailable:

```bash
sqlite3 -readonly ".../grampsdb/<id>/sqlite.db" \
  "select json_extract(json_data,'$.gramps_id') from person limit 5"
```

Never write through SQL: secondary indexes and reference maps would go stale.

## API traps

- `get_relationship_calculator()` takes no `glocale`; `get_one_relationship(db, a, b)`
  names what **b** is to **a**.
- `set_birth_ref` / `set_death_ref` take the `EventRef`, not an index.
- Gender constants: `Person.FEMALE` 0, `Person.MALE` 1, `Person.UNKNOWN` 2.
- Filter rule arguments are strings: `["I0044", "1"]`, not `["I0044", 1]`.
- A living root person removed by `LivingProxyDb` makes ancestor/descendant filters
  applied **after** it return nothing; filter first, then apply privacy (as
  `export_filtered.py` does).
- `probably_alive` widens "about" dates by `behavior.date-about-range` (default 50
  years), so `abt 1885` with no death counts as possibly alive. To judge with a
  narrower window for one run: `config.set("behavior.date-about-range", 10)` and
  `Date.ABOUT = 10` (both needed; not saved unless `config.save()` is called).
- `str(event.get_type())` gives the English label (`"Birth"`); compare types with
  `event.get_type() == EventType.BIRTH`.
