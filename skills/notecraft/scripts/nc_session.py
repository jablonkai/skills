#!/usr/bin/env python3
"""Run NoteCraft commands in one session, export a scope, or back up before writing.

    nc_session.py steps.json --notebooks DIR [--real]     run steps in order, stop at the first error
    nc_session.py --export SCOPE --to FOLDER --notebooks DIR
    nc_session.py --backup FOLDER --notebooks DIR [--notebook NB]

steps.json is a list of {"command": ID, "params": {...}} (or "ID" alone); "-" reads stdin.
A param value "$N" (a whole string) is replaced by step N's output, trimmed and made
relative to the notebooks folder, so a node.create can feed the next step's path.

One session is one notecraft-cli process. Since 0.0.43 it refuses commands that take a path
outside the notebooks folder (page.attach, backup.*, task.create, notebook.open...); those
steps go through `notecraft-cli run`, and answer in its text form. export.write has no
headless route left, so --export copies the files that export.prepare reviewed. It writes
FOLDER/<notebook>-export/<notebook>/<scope path>, named after the notebook even for a
section, and also copies the pages the scope links to; it refuses a FOLDER inside the source
notebook. `links_not_portable` lists pages with notecraft: or absolute links, which the app's
own export would make relative. --backup runs backup.now (newest copies kept) and prints the
backups made.
"""
import argparse
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nclib import Session, ToolError, add_notebooks_arg, notebooks_dir, rel  # noqa: E402

READ_ONLY = ("page.load", "tree.read", "search.", "tags.find", "notebook.check", "recycle.list", "backup.list",
             "page.versions", "page.templates", "authors.", "export.prepare", "calendar.events", "cloud.folders",
             "settings.default_format.get", "ocr.text", "open.page")
LOCAL_LINK = re.compile(r"""(?:\]\(\s*<?|\b(?:href|src)\s*=\s*["']?)(?:notecraft:|/|file:)""", re.I)
BACKUP_LINE = re.compile(r"^(\S+)  (.*)  (\d+) page\(s\)  (\d+) bytes$")


def parse_backups(text):
    """backup.now / backup.list text -> [{created, title, pages, bytes, path, notebook}]."""
    out, lines = [], text.splitlines()
    for line, path in zip(lines, lines[1:]):
        m = BACKUP_LINE.match(line)
        if m:
            path = path.strip()
            out.append({"created": m.group(1), "title": m.group(2), "pages": int(m.group(3)),
                        "bytes": int(m.group(4)), "path": path, "notebook": os.path.join(path, "notebook")})
    return out


def export(s, scope, to):
    """Copy what export.prepare reviewed to TO/<notebook>-export[-N]/<notebook>/; never overwrites."""
    review = json.loads(s.run("export.prepare", path=scope))
    root = scope if os.path.isabs(scope) else os.path.join(s.notebooks, scope)
    root = os.path.realpath(root)
    while not is_notebook(root):
        if os.path.dirname(root) == root:
            raise ToolError("no notebook found above %s" % scope)
        root = os.path.dirname(root)
    to = os.path.realpath(to)
    if (to + os.sep).startswith(root + os.sep):
        raise ToolError("choose a destination folder outside the source notebook")
    name, n = os.path.basename(root), 1
    while True:
        out = os.path.join(to, name + "-export" + ("-%d" % n if n > 1 else ""))
        try:
            os.makedirs(out)
            break
        except FileExistsError:
            n += 1
    target, links, size = os.path.join(out, name), [], 0
    try:
        for f in review["files"]:
            src, dst = os.path.join(root, f), os.path.join(target, f)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
            size += os.path.getsize(dst)
            if os.path.basename(f) in ("index.md", "index.html"):
                with open(dst, encoding="utf-8") as fh:
                    if LOCAL_LINK.search(fh.read()):
                        links.append(os.path.dirname(f))
    except OSError:
        shutil.rmtree(out)  # the folder this call made
        raise
    if size != review["bytes"] and not links:
        shutil.rmtree(out)
        raise ToolError("the notebook changed during the export (%d bytes copied, %d reviewed): run it again"
                        % (size, review["bytes"]))
    return {"exported": target, "pages": review["pages"], "files_written": len(review["files"]),
            "formats": review["formats"], "external_links": review["externalLinks"],
            "dependencies": review["dependencies"], "links_not_portable": links}


def is_notebook(path):
    try:
        with open(os.path.join(path, "_node.toml"), encoding="utf-8") as f:
            return re.search(r'^kind\s*=\s*"notebook"', f.read(), re.M) is not None
    except OSError:
        return False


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
        params = {"folder": os.path.realpath(a.backup)}
        if a.notebook:
            params["notebook"] = a.notebook
        if a.keep:
            params["keep"] = a.keep
        try:
            with Session(nb) as s:
                made = parse_backups(s.run("backup.now", **params))
        except ToolError as e:
            print("error: %s" % e, file=sys.stderr)
            return 1
        print(json.dumps(made, ensure_ascii=False, indent=2))
        if not made:
            print("error: backup.now reported no backup", file=sys.stderr)
            return 1
        return 0

    if a.export:
        if not a.to:
            sys.exit("--export needs --to FOLDER")
        nb = notebooks_dir(a.notebooks)
        os.makedirs(a.to, exist_ok=True)
        try:
            with Session(nb) as s:
                result = export(s, a.export, a.to)
        except (ToolError, OSError) as e:
            print("error: %s" % e, file=sys.stderr)
            return 1
        print(json.dumps(result, ensure_ascii=False, indent=1))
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
