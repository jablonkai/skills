"""Read-only queries against a Gramps family tree, printed as JSON.

Run it inside Gramps through run_script.sh, which binds the open tree to `db`:

  run_script.sh TREE gramps_query.py summary
  run_script.sh TREE gramps_query.py find "smith john" [--limit 50]
  run_script.sh TREE gramps_query.py person I0044
  run_script.sh TREE gramps_query.py ancestors I0044 [--gens 5]
  run_script.sh TREE gramps_query.py descendants I0044 [--gens 3]
  run_script.sh TREE gramps_query.py relationship I0044 I0045
  run_script.sh TREE gramps_query.py quality [--limit 100]
  run_script.sh TREE gramps_query.py surnames [--limit 30]
  run_script.sh TREE gramps_query.py events --type Birth --place Budapest --from 1850 --to 1900

Add `--out FILE.json` to write the result to a file instead of stdout.
"""

import argparse
import json
import sys
import unicodedata
from collections import Counter, defaultdict

from gramps.gen.datehandler import get_date
from gramps.gen.display.name import displayer as name_displayer
from gramps.gen.display.place import displayer as place_displayer
from gramps.gen.lib import ChildRefType, Person
from gramps.gen.relationship import get_relationship_calculator
from gramps.gen.utils.alive import probably_alive
from gramps.gen.utils.db import get_birth_or_fallback, get_death_or_fallback

DB = globals().get("db")
if DB is None:
    sys.exit("run this through run_script.sh, which provides `db`")

GENDER = {Person.FEMALE: "F", Person.MALE: "M", Person.UNKNOWN: "U"}


def fold(text):
    """Lowercase and strip accents so 'zielinski' matches 'Zieliński'."""
    norm = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in norm if not unicodedata.combining(c)).casefold()


def by_id(gid):
    person = DB.get_person_from_gramps_id(gid)
    if person is None:
        sys.exit(f"no person with Gramps ID {gid}")
    return person


def event_info(event):
    if event is None:
        return None
    return {
        "type": str(event.get_type()),
        "date": get_date(event) or None,
        "year": event.get_date_object().get_year() or None,
        "place": place_displayer.display_event(DB, event) or None,
        "description": event.get_description() or None,
    }


def brief(person):
    if person is None:
        return None
    birth = get_birth_or_fallback(DB, person)
    death = get_death_or_fallback(DB, person)
    return {
        "id": person.get_gramps_id(),
        "name": name_displayer.display(person),
        "gender": GENDER.get(person.get_gender(), "U"),
        "birth": event_info(birth),
        "death": event_info(death),
    }


def person_from_handle(handle):
    return DB.get_person_from_handle(handle) if handle else None


def parents_of(person):
    """(father, mother) of the main parent family, either may be None."""
    fam_h = person.get_main_parents_family_handle()
    if not fam_h:
        return None, None
    fam = DB.get_family_from_handle(fam_h)
    return person_from_handle(fam.get_father_handle()), person_from_handle(
        fam.get_mother_handle()
    )


def parent_links(person):
    """How the person is linked to the parents of their main family: (father, mother) types."""
    fam_h = person.get_main_parents_family_handle()
    if not fam_h:
        return None
    fam = DB.get_family_from_handle(fam_h)
    for ref in fam.get_child_ref_list():
        if ref.ref == person.handle:
            return str(ref.get_father_relation()), str(ref.get_mother_relation())
    return None


def children_of(person):
    for fam_h in person.get_family_handle_list():
        fam = DB.get_family_from_handle(fam_h)
        for ref in fam.get_child_ref_list():
            yield DB.get_person_from_handle(ref.ref)


def cmd_summary(args):
    years = [
        e.get_date_object().get_year()
        for e in DB.iter_events()
        if e.get_date_object().get_year()
    ]
    return {
        "people": DB.get_number_of_people(),
        "families": DB.get_number_of_families(),
        "events": DB.get_number_of_events(),
        "places": DB.get_number_of_places(),
        "sources": DB.get_number_of_sources(),
        "citations": DB.get_number_of_citations(),
        "media": DB.get_number_of_media(),
        "notes": DB.get_number_of_notes(),
        "repositories": DB.get_number_of_repositories(),
        "event_year_range": [min(years), max(years)] if years else None,
        "gender": dict(Counter(GENDER.get(p.get_gender(), "U") for p in DB.iter_people())),
        "home_person": brief(DB.get_default_person()),
    }


def cmd_find(args):
    terms = fold(args.query).split()
    hits = []
    for person in DB.iter_people():
        names = [person.get_primary_name()] + person.get_alternate_names()
        hay = " ".join(
            fold(" ".join([n.get_first_name(), n.get_surname(), n.get_call_name(), n.get_nick_name()]))
            for n in names
        ) + " " + fold(person.get_gramps_id())
        if all(t in hay for t in terms):
            hits.append(brief(person))
    hits.sort(key=lambda h: h["name"])
    return {"query": args.query, "count": len(hits), "people": hits[: args.limit]}


def cmd_person(args):
    person = by_id(args.id)
    out = brief(person)
    out["alternate_names"] = [name_displayer.display_name(n) for n in person.get_alternate_names()]
    out["events"] = [
        event_info(DB.get_event_from_handle(ref.ref)) | {"role": str(ref.get_role())}
        for ref in person.get_event_ref_list()
    ]
    father, mother = parents_of(person)
    out["father"], out["mother"] = brief(father), brief(mother)
    out["families"] = []
    for fam_h in person.get_family_handle_list():
        fam = DB.get_family_from_handle(fam_h)
        spouse_h = fam.get_mother_handle() if fam.get_father_handle() == person.handle else fam.get_father_handle()
        out["families"].append({
            "id": fam.get_gramps_id(),
            "relationship": str(fam.get_relationship()),
            "spouse": brief(person_from_handle(spouse_h)),
            "events": [event_info(DB.get_event_from_handle(r.ref)) for r in fam.get_event_ref_list()],
            "children": [brief(DB.get_person_from_handle(r.ref)) for r in fam.get_child_ref_list()],
        })
    out["probably_alive"] = bool(probably_alive(person, DB))
    out["notes"] = [DB.get_note_from_handle(h).get() for h in person.get_note_list()]
    out["citations"] = len(person.get_citation_list())
    return out


def cmd_ancestors(args):
    """Ahnentafel numbering: subject 1, father 2n, mother 2n+1."""
    root = by_id(args.id)
    rows, frontier = [], [(1, root)]
    for gen in range(1, args.gens + 1):
        nxt = []
        for num, person in frontier:
            row = {"ahnentafel": num, "generation": gen} | brief(person)
            links = parent_links(person)
            if links and links != ("Birth", "Birth"):
                # Not a birth link: adopted, stepchild, foster, custom... say so.
                row["parent_link"] = {"father": links[0], "mother": links[1]}
            rows.append(row)
            father, mother = parents_of(person)
            if father:
                nxt.append((2 * num, father))
            if mother:
                nxt.append((2 * num + 1, mother))
        frontier = nxt
        if not frontier:
            break
    return {"root": args.id, "generations": args.gens, "count": len(rows), "ancestors": rows}


def cmd_descendants(args):
    root = by_id(args.id)
    rows, seen = [], set()

    def walk(person, gen, number):
        if person.handle in seen:
            return
        seen.add(person.handle)
        rows.append({"generation": gen, "number": number} | brief(person))
        if gen >= args.gens:
            return
        for i, child in enumerate(children_of(person), 1):
            walk(child, gen + 1, f"{number}.{i}")

    walk(root, 1, "1")
    return {"root": args.id, "generations": args.gens, "count": len(rows), "descendants": rows}


def cmd_relationship(args):
    calc = get_relationship_calculator()
    a, b = by_id(args.a), by_id(args.b)
    text = calc.get_one_relationship(DB, a, b)
    texts, commons = calc.get_all_relationships(DB, a, b)
    paths = []
    for rel, handles in zip(texts, commons):
        paths.append({
            "relationship": rel,
            "common_ancestors": [brief(DB.get_person_from_handle(h)) for h in handles if h],
        })
    return {
        "a": brief(a),
        "b": brief(b),
        "relationship_of_b_to_a": text or "not related",
        "all_paths": paths,
    }


def cmd_quality(args):
    issues = defaultdict(list)
    keys = defaultdict(list)
    for person in DB.iter_people():
        b = brief(person)
        if b["gender"] == "U":
            issues["unknown_gender"].append(b)
        if not b["birth"] or not b["birth"]["year"]:
            issues["no_birth_year"].append(b)
        if not person.get_main_parents_family_handle() and not person.get_family_handle_list():
            issues["disconnected"].append(b)
        if b["birth"] and b["death"] and b["birth"]["year"] and b["death"]["year"]:
            age = b["death"]["year"] - b["birth"]["year"]
            if age < 0:
                issues["death_before_birth"].append(b)
            elif age > 105:
                issues["age_over_105"].append(b)
        father, mother = parents_of(person)
        for parent in (father, mother):
            pb = brief(parent) if parent else None
            if pb and pb["birth"] and pb["birth"]["year"] and b["birth"] and b["birth"]["year"]:
                gap = b["birth"]["year"] - pb["birth"]["year"]
                if gap < 13 or gap > 70:
                    issues["implausible_parent_age"].append(b | {"parent": pb["id"], "parent_age": gap})
            # A mother cannot die before the birth; a father at most ~1 year before.
            if pb and pb["death"] and pb["death"]["year"] and b["birth"] and b["birth"]["year"]:
                slack = 0 if parent is mother else 1
                if pb["death"]["year"] < b["birth"]["year"] - slack:
                    issues["parent_died_before_birth"].append(b | {"parent": pb["id"], "parent_death": pb["death"]["year"]})
        for fam_h in person.get_parent_family_handle_list():
            fam = DB.get_family_from_handle(fam_h)
            for ref in fam.get_child_ref_list():
                if ref.ref != person.handle:
                    continue
                rels = (ref.get_father_relation(), ref.get_mother_relation())
                if any(int(r) != ChildRefType.BIRTH for r in rels):
                    issues["non_birth_parent_link"].append(
                        b | {"family": fam.get_gramps_id(), "father_link": str(rels[0]), "mother_link": str(rels[1])})
        name = person.get_primary_name()
        key = (fold(name.get_surname()), fold(name.get_first_name()))
        if key != ("", ""):
            keys[key].append(b)
    for event in DB.iter_events():
        if not event.get_date_object().get_year() and not event.get_place_handle():
            issues["event_without_date_or_place"].append({"id": event.get_gramps_id(), "type": str(event.get_type())})
    for group in keys.values():
        if len(group) < 2:
            continue
        years = [g["birth"]["year"] for g in group if g["birth"] and g["birth"]["year"]]
        if len(years) < 2 or max(years) - min(years) <= 2:
            issues["possible_duplicates"].append([g["id"] for g in group])
    return {
        "counts": {k: len(v) for k, v in sorted(issues.items())},
        "issues": {k: v[: args.limit] for k, v in sorted(issues.items())},
    }


def cmd_surnames(args):
    counts = Counter(p.get_primary_name().get_surname() or "(none)" for p in DB.iter_people())
    return {"distinct": len(counts), "top": counts.most_common(args.limit)}


def cmd_events(args):
    rows = []
    for event in DB.iter_events():
        info = event_info(event)
        if args.type and fold(info["type"]) != fold(args.type):
            continue
        if args.place and fold(args.place) not in fold(info["place"] or ""):
            continue
        year = info["year"]
        if (args.year_from or args.year_to) and not year:
            continue
        if args.year_from and year < args.year_from:
            continue
        if args.year_to and year > args.year_to:
            continue
        people = [
            name_displayer.display(DB.get_person_from_handle(h))
            for cls, h in DB.find_backlink_handles(event.handle, ["Person"])
        ]
        rows.append({"id": event.get_gramps_id()} | info | {"people": people})
    rows.sort(key=lambda r: (r["year"] or 0, r["id"]))
    return {"count": len(rows), "events": rows[: args.limit]}


def main():
    ap = argparse.ArgumentParser(prog="gramps_query.py")
    ap.add_argument("--out", help="write JSON here instead of stdout")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("summary")
    p = sub.add_parser("find"); p.add_argument("query"); p.add_argument("--limit", type=int, default=50)
    p = sub.add_parser("person"); p.add_argument("id")
    p = sub.add_parser("ancestors"); p.add_argument("id"); p.add_argument("--gens", type=int, default=5)
    p = sub.add_parser("descendants"); p.add_argument("id"); p.add_argument("--gens", type=int, default=3)
    p = sub.add_parser("relationship"); p.add_argument("a"); p.add_argument("b")
    p = sub.add_parser("quality"); p.add_argument("--limit", type=int, default=100)
    p = sub.add_parser("surnames"); p.add_argument("--limit", type=int, default=30)
    p = sub.add_parser("events")
    p.add_argument("--type"); p.add_argument("--place")
    p.add_argument("--from", dest="year_from", type=int); p.add_argument("--to", dest="year_to", type=int)
    p.add_argument("--limit", type=int, default=500)
    args = ap.parse_args()
    result = globals()["cmd_" + args.cmd](args)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"wrote {args.out}")
    else:
        print(text)


main()
