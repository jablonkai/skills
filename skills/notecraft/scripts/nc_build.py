#!/usr/bin/env python3
"""Build a NoteCraft notebook (or add to one) from a JSON spec, then read every page back.

    nc_build.py SPEC.json --notebooks DIR [--author NAME] [--dry-run] [--real]

Spec (relative files resolve against the spec's folder):

    {"notebook": "Trip 2027", "format": "cmgfm", "color": "blue",
     "children": [
       {"section": "Planning", "color": "teal", "children": [
          {"page": "Packing list", "body": "- [ ] Passport\\n- [ ] Charger\\n"},
          {"page": "Kickoff", "template": "builtin:meeting-notes"},
          {"page": "Budget", "body_file": "budget.md",
           "attach": ["receipt.pdf", {"file": "map.png", "show": "picture"}],
           "paper": "grid-small", "paper_color": "yellow",
           "children": [{"page": "Flights", "body": "..."}]}]},
       {"group": "Archive", "children": [{"section": "2026", "children": []}]}]}

Instead of "notebook", "into": "work/projects" adds the children under an existing node.
A new notebook is created empty (no stray "New Section 1" / "Untitled page").
"format" (html or cmgfm) may sit on the notebook, a section, a group or a page; a page
with body_file *.md or *.html takes that format unless it names one. An html page's body
must be HTML (what goes inside <body>): Markdown saved there stays literal text.
template_options: parameters for a calendar template (year, month, week_start, first_month,
style, layout, size; NoteCraft 0.0.46+), e.g. {"year": 2027, "month": 2, "week_start": 1}.
attach: each file is copied into the page's assets folder; "show" is picture (default for
images), link (default otherwise) or none, and adds an image or a link at the end of the body.

Exit 0 when every page reads back with its title and body and notebook.check finds no
problem; prints a JSON summary with each page's path.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nclib import Session, ToolError, add_notebooks_arg, check_problems, notebooks_dir, rel  # noqa: E402

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".heic", ".avif"}

CALENDAR_OPTIONS = {"year", "month", "week_start", "first_month", "style", "layout", "size"}


def norm(text):
    return "\n".join(line.rstrip() for line in (text or "").strip().splitlines())


class Builder:
    def __init__(self, s, base, author, dry):
        self.s, self.base, self.author, self.dry = s, base, author, dry
        self.pages, self.log = [], []

    def path_of(self, created):
        return rel(created, self.s.notebooks)

    def say(self, line):
        self.log.append(line)
        print(line, file=sys.stderr)

    def node(self, parent, item, fmt, depth):
        kinds = [k for k in ("section", "group", "page") if k in item]
        if len(kinds) != 1:
            raise ToolError("each child needs exactly one of section, group or page: %s" % json.dumps(item)[:120])
        kind = kinds[0]
        title = item[kind]
        fmt = item.get("format", fmt)
        if kind == "page":
            return self.page(parent, item, fmt, depth)
        cmd_kind = "section-group" if kind == "group" else "section"
        params = {"parent": parent, "kind": cmd_kind, "title": title}
        if "format" in item:
            params["format"] = item["format"]
        self.say("%s%s %s" % ("  " * depth, cmd_kind, title))
        path = "%s/<%s>" % (parent, title) if self.dry else self.path_of(self.s.run("node.create", **params))
        if item.get("color") and not self.dry:
            self.s.run("node.color", path=path, color=item["color"])
        for child in item.get("children", []):
            self.node(path, child, fmt, depth + 1)
        return path

    def page(self, parent, item, fmt, depth):
        title = item["page"]
        body = item.get("body")
        if "body_file" in item:
            bf = os.path.join(self.base, item["body_file"])
            with open(bf, encoding="utf-8") as f:
                body = f.read()
            ext = os.path.splitext(bf)[1].lower()
            if "format" not in item:
                fmt = {".md": "cmgfm", ".markdown": "cmgfm", ".html": "html", ".htm": "html"}.get(ext, fmt)
        if body is not None and fmt == "html" and not body.lstrip().startswith("<"):
            raise ToolError("page %r is html but its body is not HTML; give it \"format\": \"cmgfm\" "
                            "or an HTML body" % title)
        options = item.get("template_options") or {}
        unknown = sorted(set(options) - CALENDAR_OPTIONS)
        if unknown or (options and "template" not in item):
            raise ToolError("page %r: template_options needs a template and takes only %s%s" % (
                title, ", ".join(sorted(CALENDAR_OPTIONS)), "; got " + ", ".join(unknown) if unknown else ""))
        self.say("%spage %s%s" % ("  " * depth, title, " (%s)" % item["template"] if "template" in item else ""))
        if self.dry:
            path = "%s/<%s>" % (parent, title)
        else:
            if "template" in item:
                path = self.path_of(self.s.run("page.from_template", parent=parent, template=item["template"],
                                               **options))
                self.s.run("node.title", path=path, title=title)  # template pages come untitled
            else:
                params = {"parent": parent, "kind": "page", "title": title}
                if fmt:
                    params["format"] = fmt
                path = self.path_of(self.s.run("node.create", **params))
            pfmt, _, current = self.s.load(path)
            extra, stored_files = [], []
            for a in item.get("attach", []):
                a = {"file": a} if isinstance(a, str) else a
                src = os.path.realpath(os.path.join(self.base, a["file"]))
                stored = self.s.run("page.attach", path=path, source=src).strip()
                stored_files.append(stored)
                show = a.get("show") or ("picture" if os.path.splitext(src)[1].lower() in IMAGE_EXT else "link")
                name = os.path.basename(stored)
                if show == "picture":
                    extra.append("![%s](%s)" % (name, stored) if pfmt == "cmgfm" else
                                 '<p><img src="%s" alt="%s"></p>' % (stored, name))
                elif show == "link":
                    extra.append("[%s](%s)" % (name, stored) if pfmt == "cmgfm" else
                                 '<p><a href="%s">%s</a></p>' % (stored, name))
            if body is not None or extra:
                new = body if body is not None else current
                if extra:
                    new = new.rstrip("\n") + "\n\n" + "\n\n".join(extra) + "\n"
                params = {"path": path, "body": new}
                if self.author:
                    params["author"] = self.author
                self.s.run("page.save", **params)
                body = new
            if item.get("paper") or item.get("paper_color"):
                pp = {"path": path}
                if item.get("paper"):
                    pp["paper"] = item["paper"]
                if item.get("paper_color"):
                    pp["color"] = item["paper_color"]
                self.s.run("page.paper", **pp)
            self.pages.append({"path": path, "title": title, "body": body, "attachments": stored_files})
        for child in item.get("children", []):
            self.page(path, child, item.get("format", fmt), depth + 1) if "page" in child else \
                self.node(path, child, fmt, depth + 1)
        return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    add_notebooks_arg(ap)
    ap.add_argument("--author", help="name noted on every saved page")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--real", action="store_true", help="allow writing into ~/Documents/NoteCraft (back it up first)")
    a = ap.parse_args()
    nb = notebooks_dir(a.notebooks, writes=not a.dry_run, allow_real=a.real)
    with open(a.spec, encoding="utf-8") as f:
        spec = json.load(f)
    base = os.path.dirname(os.path.abspath(a.spec))
    problems = []
    with Session(nb) as s:
        b = Builder(s, base, a.author, a.dry_run)
        fmt = spec.get("format")
        try:
            if "into" in spec:
                root = spec["into"]
                if not s.tree(root):
                    raise ToolError("into: %s is not in %s" % (root, nb))
                notebook = root.split("/")[0]
            else:
                title = spec["notebook"]
                if any(n["kind"] == "notebook" and n["title"] == title for n in s.tree()):
                    raise ToolError("a notebook titled %r is already there; use \"into\" to add to it" % title)
                b.say("notebook %s" % title)
                if a.dry_run:
                    root = "<%s>" % title
                else:
                    params = {"name": title, "empty": True}
                    if fmt:
                        params["format"] = fmt
                    root = rel(s.run("notebook.create", **params), nb)
                    if spec.get("color"):
                        s.run("node.color", path=root, color=spec["color"])
                notebook = root
            for child in spec.get("children", []):
                b.node(root, child, fmt, 1)
        except (ToolError, KeyError, OSError) as e:
            print(json.dumps({"ok": False, "error": str(e), "done": b.log}, ensure_ascii=False, indent=1))
            return 1
        if a.dry_run:
            print(json.dumps({"ok": True, "dry_run": True, "plan": b.log}, ensure_ascii=False, indent=1))
            return 0
        # read-back
        for p in b.pages:
            fmt_, title, body = s.load(p["path"])
            if title != p["title"]:
                problems.append("%s: title %r, expected %r" % (p["path"], title, p["title"]))
            if p["body"] is not None and norm(body) != norm(p["body"]):
                problems.append("%s: body differs after save" % p["path"])
            p["format"] = fmt_
            p.pop("body")
            for att in p["attachments"]:
                if not os.path.isfile(os.path.join(nb, p["path"], att)):
                    problems.append("%s: attachment %s missing" % (p["path"], att))
        check = check_problems(s.run("notebook.check", path=notebook))
        problems += ["notebook.check: %s" % json.dumps(c, ensure_ascii=False) for c in check]
    print(json.dumps({"ok": not problems, "notebook": notebook, "check_problems": len(check), "pages": b.pages,
                      "problems": problems}, ensure_ascii=False, indent=1))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
