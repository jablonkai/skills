"""Export part of a Gramps tree, with privacy filters the plain CLI export lacks.

`gramps -e` always writes the whole tree, living people and private records
included. This runs Gramps' own exporters on the proxy chain the GUI export
assistant uses, but selects people first: person filter -> private records ->
living people -> drop records no remaining person references. Filtering first
matters: a living root person would otherwise be removed before their
ancestors or descendants could be found.

Two things the GUI export does not do:
- "About" birth dates are judged with a 10-year window (--about-range) instead of
  Gramps' default 50, so an ancestor born "abt 1885" is not mistaken for someone
  possibly alive and dropped.
- The GEDCOM header's FILE line keeps only the file name, not the local path.
- Event descriptions that name a living person who was removed or anonymised
  (Gramps writes "Marriage of Page, Vernett and Norman, Dorothy") are blanked in
  the export; the tree itself is not changed.

  run_script.sh TREE export_filtered.py OUT.ged
      [--people ancestors:I0044 descendants:I0044 ...]   union of person sets
      [--living exclude|surname|replace|fullname|include] (default: exclude)
      [--years-after-death 0]  treat people dead fewer years ago as living
      [--keep-private]         keep records marked private (default: drop them)
      [--about-range 10]       years either side of an "about" date (Gramps default 50)

Prints JSON: counts written, and the living people withheld (id, name, birth)
so you can check nobody was dropped by mistake.

Person sets: ancestors:ID, descendants:ID, descendant-families:ID (descendants
plus their spouses), related:ID (shares a common ancestor), ids:ID+ID+ID,
custom:FILTER_NAME (a saved custom person filter). Without --people the whole
tree is exported. The format comes from OUT's extension: ged, gramps, gpkg,
gw, csv, vcf, wft.
"""

import argparse
import json
import re
import sys
import unicodedata

from gramps.cli.user import User
from gramps.gen.filters import CustomFilters, GenericFilterFactory, rules
from gramps.gen.config import config
from gramps.gen.datehandler import get_date
from gramps.gen.display.name import displayer as name_displayer
from gramps.gen.lib import Date
from gramps.gen.plug import BasePluginManager
from gramps.gen.proxy import FilterProxyDb, LivingProxyDb, PrivateProxyDb
from gramps.gen.proxy import ReferencedBySelectionProxyDb
from gramps.gen.utils.alive import probably_alive
from gramps.gen.utils.db import get_birth_or_fallback

DB = globals().get("db")
if DB is None:
    sys.exit("run this through run_script.sh, which provides `db`")

LIVING = {
    "exclude": LivingProxyDb.MODE_EXCLUDE_ALL,
    "surname": LivingProxyDb.MODE_INCLUDE_LAST_NAME_ONLY,
    "fullname": LivingProxyDb.MODE_INCLUDE_FULL_NAME_ONLY,
    "replace": LivingProxyDb.MODE_REPLACE_COMPLETE_NAME,
    "include": None,
}
SET_RULES = {
    "ancestors": rules.person.IsAncestorOf,
    "descendants": rules.person.IsDescendantOf,
    "descendant-families": rules.person.IsDescendantFamilyOf,
    "related": rules.person.HasCommonAncestorWith,
}


def need_person(gid):
    if DB.get_person_from_gramps_id(gid) is None:
        sys.exit(f"no person with Gramps ID {gid}")
    return gid


def person_filter(specs):
    flt = GenericFilterFactory("Person")()
    flt.set_logical_op("or")
    for spec in specs:
        kind, _, value = spec.partition(":")
        if kind in SET_RULES:
            args = [need_person(value)] if kind == "related" else [need_person(value), "1"]
            flt.add_rule(SET_RULES[kind](args))
        elif kind == "ids":
            for gid in value.split("+"):
                flt.add_rule(rules.person.HasIdOf([need_person(gid)]))
        elif kind == "custom":
            names = [f.get_name() for f in CustomFilters.get_filters("Person")]
            if value not in names:
                sys.exit(f"no custom person filter {value!r}; saved filters: {names}")
            flt.add_rule(rules.person.MatchesFilter([value]))
        else:
            sys.exit(f"unknown person set {spec!r}")
    return flt


def norm(text):
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    return " ".join(re.sub(r"[^\w]+", " ", text).split())


def name_forms(person):
    name = person.get_primary_name()
    first, last = norm(name.get_first_name()), norm(name.get_surname())
    if not first or not last:
        return set()
    return {f"{first} {last}", f"{last} {first}"}


def scrub_descriptions(dbase, forms):
    """Blank event descriptions naming any of `forms` in what the exporter reads."""
    scrubbed = set()

    def clean(event):
        if event is not None and forms:
            text = f" {norm(event.get_description())} "
            if any(f" {f} " in text for f in forms):
                event.set_description("")
                scrubbed.add(event.handle)
        return event

    get_event = dbase.get_event_from_handle
    iter_events = dbase.iter_events
    dbase.get_event_from_handle = lambda handle: clean(get_event(handle))
    dbase.iter_events = lambda: (clean(e) for e in iter_events())
    return scrubbed


def exporter_for(path):
    ext = path.rsplit(".", 1)[-1].lower()
    pmgr = BasePluginManager.get_instance()
    for plugin in pmgr.get_export_plugins():
        if plugin.get_extension() == ext:
            return plugin.get_export_function()
    known = sorted({p.get_extension() for p in pmgr.get_export_plugins()})
    sys.exit(f"no exporter for .{ext}; known: {known}")


def main():
    ap = argparse.ArgumentParser(prog="export_filtered.py")
    ap.add_argument("out")
    ap.add_argument("--people", nargs="+", default=[])
    ap.add_argument("--living", choices=LIVING, default="exclude")
    ap.add_argument("--years-after-death", type=int, default=0)
    ap.add_argument("--keep-private", action="store_true")
    ap.add_argument("--about-range", type=int, default=10)
    args = ap.parse_args()

    # In memory only: never saved to gramps.ini.
    config.set("behavior.date-about-range", args.about_range)
    Date.ABOUT = args.about_range

    export = exporter_for(args.out)
    user = User(quiet=True)
    dbase = DB
    if args.people:
        dbase = FilterProxyDb(dbase, person_filter(args.people), user=user)
    if not args.keep_private:
        dbase = PrivateProxyDb(dbase)
    withheld = []
    if LIVING[args.living] is not None:
        for person in dbase.iter_people():
            if probably_alive(person, dbase, None, args.years_after_death):
                birth = get_birth_or_fallback(DB, person)
                withheld.append({"id": person.get_gramps_id(), "name": name_displayer.display(person),
                                 "birth": get_date(birth) if birth else None})
        dbase = LivingProxyDb(dbase, LIVING[args.living], years_after_death=args.years_after_death)
    dbase = ReferencedBySelectionProxyDb(dbase, all_people=True)
    forms = set()
    for item in withheld:
        forms |= name_forms(DB.get_person_from_gramps_id(item["id"]))
    scrubbed = scrub_descriptions(dbase, forms)

    ok = export(dbase, args.out, user, None)
    if ok is False:
        sys.exit(f"export to {args.out} failed")
    if args.out.lower().endswith(".ged"):
        # The GEDCOM header records the full local path (and so the user name).
        with open(args.out, encoding="utf-8") as fh:
            text = fh.read()
        base = args.out.rsplit("/", 1)[-1]
        text = re.sub(r"^1 FILE .*$", lambda m: f"1 FILE {base}", text, count=1, flags=re.M)
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    print(json.dumps({
        "out": args.out,
        "people": dbase.get_number_of_people(),
        "families": dbase.get_number_of_families(),
        "events": dbase.get_number_of_events(),
        "living": args.living,
        "private_records": "kept" if args.keep_private else "dropped",
        "people_sets": args.people or ["whole tree"],
        "about_range_years": args.about_range,
        "living_withheld": withheld if args.living == "exclude" else [],
        "living_anonymised": withheld if args.living not in ("exclude", "include") else [],
        "event_descriptions_blanked": len(scrubbed),
    }, ensure_ascii=False, indent=1))


main()
