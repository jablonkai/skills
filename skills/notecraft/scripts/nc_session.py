#!/usr/bin/env python3
"""Run NoteCraft commands in one session, export a scope, or back up before writing.

    nc_session.py steps.json --notebooks DIR [--real]     run steps in order, stop at the first error
    nc_session.py --export SCOPE --to FOLDER --notebooks DIR
    nc_session.py --backup FOLDER --notebooks DIR [--notebook NB]

steps.json is a list of {"command": ID, "params": {...}} (or "ID" alone); "-" reads stdin.
A param value "$N" (a whole string) is replaced by step N's output, trimmed and made
relative to the notebooks folder, so a node.create can feed the next step's path.

One session is one notecraft-cli process: export.prepare and export.write must share it,
which is why `notecraft-cli run export.write` alone fails with "review an export before
writing it". --export writes FOLDER/<notebook>-export/<notebook>/<scope path>, named after
the notebook even for a section, and also copies the pages the scope links to; it refuses
a FOLDER inside the source notebook. --backup runs backup.now (newest copies kept) and
prints the backups made.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nclib import Session, ToolError, add_notebooks_arg, notebooks_dir, rel  # noqa: E402

READ_ONLY = ("page.load", "tree.read", "search.", "tags.find", "notebook.check", "recycle.list", "backup.list",
             "page.versions", "page.templates", "authors.", "export.prepare", "calendar.events", "cloud.folders",
             "settings.default_format.get", "ocr.text", "open.page")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("steps", nargs="?")
    add_notebooks_arg(ap)
    ap.add_argument("--export", metavar="SCOPE", help="page, section, group or notebook to export")
    ap.add_argument("--to", help="existing folder for --export, outside the notebook")
    ap.add_argument("--backup", metavar="FOLDER", help="back up into FOLDER now")
    ap.add_argument("--notebook", help="with --backup: only this notebook")
    ap.add_argument("--keep", type=int, help="with --backup: copies of each notebook to keep")
    ap.add_argument("--real", action="store_true", help="allow writing into ~/Documents/NoteCraft (back it up first)")
    a = ap.parse_args()

    if a.backup:
        nb = notebooks_dir(a.notebooks)
        os.makedirs(a.backup, exist_ok=True)
        with Session(nb) as s:
            params = {"folder": os.path.realpath(a.backup)}
            if a.notebook:
                params["notebook"] = a.notebook
            if a.keep:
                params["keep"] = a.keep
            print(s.run("backup.now", **params).strip())  # JSON list of the backups made
        return 0

    if a.export:
        if not a.to:
            sys.exit("--export needs --to FOLDER")
        nb = notebooks_dir(a.notebooks)
        os.makedirs(a.to, exist_ok=True)
        with Session(nb) as s:
            try:
                review = json.loads(s.run("export.prepare", path=a.export))
                out = s.run("export.write", folder=os.path.realpath(a.to)).strip()
            except ToolError as e:
                print("error: %s" % e, file=sys.stderr)
                return 1
        files = sum(len(fs) for _, _, fs in os.walk(out))
        print(json.dumps({"exported": out, "pages": review.get("pages"), "files_written": files,
                          "files_reviewed": len(review.get("files", [])), "formats": review.get("formats"),
                          "external_links": review.get("externalLinks"),
                          "dependencies": review.get("dependencies")}, ensure_ascii=False, indent=1))
        return 0

    if not a.steps:
        ap.error("give steps.json, --export or --backup")
    raw = sys.stdin.read() if a.steps == "-" else open(a.steps, encoding="utf-8").read()
    steps = json.loads(raw)
    writes = any(not (st if isinstance(st, str) else st["command"]).startswith(READ_ONLY) for st in steps)
    nb = notebooks_dir(a.notebooks, writes=writes, allow_real=a.real)
    outputs = []
    with Session(nb) as s:
        for i, st in enumerate(steps, 1):
            cmd, params = (st, {}) if isinstance(st, str) else (st["command"], dict(st.get("params", {})))
            for k, v in params.items():
                if isinstance(v, str) and v.startswith("$") and v[1:].isdigit():
                    params[k] = rel(outputs[int(v[1:]) - 1], nb)
            try:
                out = s.run(cmd, **params)
            except ToolError as e:
                print("step %d (%s) failed: %s" % (i, cmd, e), file=sys.stderr)
                return 1
            outputs.append(out)
            print("## %d %s\n%s" % (i, cmd, out.rstrip()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
