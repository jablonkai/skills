#!/usr/bin/env python3
"""Read NoteCraft notebooks back: tree, one page, to-dos, folder check, hashes.

    nc_verify.py tree [PATH] --notebooks DIR [--json]
    nc_verify.py page PATH --notebooks DIR [--title T] [--format html|cmgfm]
                 [--contains TEXT ...] [--no-placeholders] [--author NAME] [--body]
    nc_verify.py todos [SCOPE] --notebooks DIR [--open] [--tag ID] [--format md|csv|json]
    nc_verify.py check NOTEBOOK... --notebooks DIR
    nc_verify.py hash DIR > before.sha256 ; nc_verify.py hash DIR --against before.sha256

`page` prints the format, title, authors, attachments and size, and exits 1 when a
given expectation fails. `todos` groups tags.find hits by page (section / page title and
path). `check` exits 1 on any notebook.check problem. `hash` proves a folder (a vault
being imported, a notebook only read) was left untouched.
"""
import argparse
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nclib import (PLACEHOLDER, ToolError, add_notebooks_arg, check_problems, notebooks_dir,  # noqa: E402
                   parse_tree, rel, run_cli, sha256, split_load)

TAG_HEAD = re.compile(r"^(?P<tag>[^:]+): (?P<text>.*)$")


def page_file(nb, path):
    for name in ("index.md", "index.html"):
        f = os.path.join(nb, path, name)
        if os.path.isfile(f):
            return f
    return None


def page_authors(fpath):
    with open(fpath, encoding="utf-8") as f:
        head = f.read(4096)
    m = re.search(r'^authors: (.*)$', head, re.M) or re.search(r'name="notecraft:authors" content="([^"]*)"', head)
    return [x.strip() for x in m.group(1).split(",")] if m else []


def cmd_page(a, nb):
    proc = run_cli(["run", "page.load", "path=" + a.path], nb, check=False)
    if proc.returncode != 0:
        print("FAIL: %s" % (proc.stderr or proc.stdout).strip())
        return 1
    fmt, title, body = split_load(proc.stdout)
    fpath = page_file(nb, a.path)
    authors = page_authors(fpath) if fpath else []
    assets = os.path.join(nb, a.path, "assets")
    files = sorted(os.listdir(assets)) if os.path.isdir(assets) else []
    todo_open = len(re.findall(r"^\s*[-*] \[ \]|&#9744;|\u2610", body, re.M))
    todo_done = len(re.findall(r"^\s*[-*] \[[xX]\]|&#9745;|\u2611", body, re.M))
    info = {"path": a.path, "format": fmt, "title": title, "chars": len(body), "authors": authors,
            "assets": files, "todos_open": todo_open, "todos_done": todo_done,
            "placeholders": PLACEHOLDER.findall(body)}
    print(json.dumps(info, ensure_ascii=False, indent=1))
    if a.body:
        print(body)
    fails = []
    if a.title and title != a.title:
        fails.append("title is %r, expected %r" % (title, a.title))
    if a.format and fmt != a.format:
        fails.append("format is %s, expected %s" % (fmt, a.format))
    for t in a.contains or []:
        if t not in body:
            fails.append("body lacks %r" % t)
    if a.no_placeholders and info["placeholders"]:
        fails.append("placeholders left: %s" % ", ".join(info["placeholders"]))
    if a.author and a.author not in authors:
        fails.append("author %r not among %s" % (a.author, authors))
    for f in fails:
        print("FAIL: " + f)
    return 1 if fails else 0


def cmd_todos(a, nb):
    args = ["run", "tags.find", "limit=2000"]
    if a.scope:
        args.append("scope=" + a.scope)
    if a.open:
        args.append("unchecked=true")
    if a.tag:
        args.append("tag=" + a.tag)
    lines = run_cli(args, nb).stdout.splitlines()
    hits, cur = [], None
    for line in lines:
        if line.startswith("    ") and cur:
            where, _, full = line.strip().rpartition("  ")
            cur.update(page=where, path=rel(full, nb))
            if re.sub(r"^\[[ xX]\]", "", cur["text"]).strip():  # template pages hold empty "- [ ]" lines
                hits.append(cur)
            cur = None
        elif line.strip():
            m = TAG_HEAD.match(line)
            cur = {"tag": m.group("tag") if m else "", "text": m.group("text") if m else line}
    if a.format == "json":
        print(json.dumps(hits, ensure_ascii=False, indent=1))
    elif a.format == "csv":
        w = csv.writer(sys.stdout)
        w.writerow(["tag", "text", "page", "path"])
        for h in hits:
            w.writerow([h["tag"], h["text"], h["page"], h["path"]])
    else:
        by_page = {}
        for h in hits:
            by_page.setdefault((h["page"], h["path"]), []).append(h)
        for (page, path), items in by_page.items():
            print("## %s\n`%s`\n" % (page, path))
            for h in items:
                text = h["text"]
                if h["tag"] != "To Do":
                    text = "%s: %s" % (h["tag"], text)
                print("- %s" % text)
            print()
        print("%d item(s) on %d page(s)" % (len(hits), len(by_page)))
    return 0


def cmd_hash(a):
    root = os.path.realpath(a.dir)
    cur = {}
    for d, dirs, files in os.walk(root):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(d, f)
            cur[os.path.relpath(p, root)] = sha256(p)
    if not a.against:
        for k, v in cur.items():
            print("%s  %s" % (v, k))
        return 0
    old = {}
    with open(a.against, encoding="utf-8") as f:
        for line in f:
            h, _, k = line.rstrip("\n").partition("  ")
            old[k] = h
    changed = [k for k in old if k in cur and cur[k] != old[k]]
    gone = [k for k in old if k not in cur]
    new = [k for k in cur if k not in old]
    for label, items in (("changed", changed), ("removed", gone), ("added", new)):
        for k in items:
            print("%s: %s" % (label, k))
    print("untouched" if not (changed or gone or new) else "MODIFIED")
    return 0 if not (changed or gone or new) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tree")
    t.add_argument("path", nargs="?")
    t.add_argument("--json", action="store_true")
    p = sub.add_parser("page")
    p.add_argument("path")
    p.add_argument("--title")
    p.add_argument("--format", choices=["html", "cmgfm"])
    p.add_argument("--contains", action="append")
    p.add_argument("--no-placeholders", action="store_true")
    p.add_argument("--author")
    p.add_argument("--body", action="store_true", help="also print the body")
    td = sub.add_parser("todos")
    td.add_argument("scope", nargs="?")
    td.add_argument("--open", action="store_true", help="only unticked To Do items")
    td.add_argument("--tag", help="only this tag id (todo, important, question, ...)")
    td.add_argument("--format", choices=["md", "csv", "json"], default="md")
    c = sub.add_parser("check")
    c.add_argument("notebook", nargs="+")
    h = sub.add_parser("hash")
    h.add_argument("dir")
    h.add_argument("--against")
    for sp in (t, p, td, c):
        add_notebooks_arg(sp)
    a = ap.parse_args()
    if a.cmd == "hash":
        return cmd_hash(a)
    nb = notebooks_dir(a.notebooks)
    try:
        if a.cmd == "tree":
            # `notecraft-cli tree PATH` ignores PATH; tree.read honours it
            out = run_cli(["run", "tree.read"] + (["path=" + a.path] if a.path else []), nb).stdout
            if a.json:
                print(json.dumps(parse_tree(out), ensure_ascii=False, indent=1))
            else:
                print(out.rstrip())
            return 0
        if a.cmd == "page":
            return cmd_page(a, nb)
        if a.cmd == "todos":
            return cmd_todos(a, nb)
        if a.cmd == "check":
            bad = 0
            for n in a.notebook:
                out = run_cli(["run", "notebook.check", "path=" + n], nb, check=False)
                text = (out.stdout + out.stderr).strip()
                print("%s: %s" % (n, text))
                bad += out.returncode != 0 or bool(check_problems(out.stdout))
            return 1 if bad else 0
    except ToolError as e:
        print("FAIL: %s" % e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
