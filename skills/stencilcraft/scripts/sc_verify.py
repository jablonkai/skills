#!/usr/bin/env python3
"""Read back StencilCraft documents and exports.

    sc_verify.py doc FILE.stencilcraft [--shapes N] [--op KIND=N]... [--closed KIND]...
                     [--texts T]... [--within-board] [--json]
    sc_verify.py diff BEFORE.stencilcraft AFTER.stencilcraft     # which shapes changed
    sc_verify.py svg FILE.svg                                     # paths per operation, size
    sc_verify.py gcode FILE.gcode                                 # operations, moves, power, extent
    sc_verify.py tiles PREFIX                                     # PREFIX-00.svg … and sizes
    sc_verify.py render FILE.stencilcraft OUT.png [--dpi 150]     # picture to look at
    sc_verify.py dryrun FILE.stencilcraft --model ID [--media M] [--layer NAME:SET]... [--out F]

`doc` lists board, kerf, layers, shapes per operation and per shape its layer, operation,
contours (open ones too), bounds and text, and fails (exit 1) on a broken expectation, a shape
in two operations, a shape with no operation or one outside the board. `dryrun` wraps
`stencilcraft-cli cut` without --device: nothing reaches a cutter.
"""
import argparse
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sclib  # noqa: E402


def cmd_doc(a):
    doc = sclib.Doc(a.file).summary()
    problems = []
    if a.shapes is not None and doc["shapes"] != a.shapes:
        problems.append("shapes: %s, expected %s" % (doc["shapes"], a.shapes))
    for spec in a.op:
        kind, n = spec.split("=")
        if doc["operations"].get(kind, 0) != int(n):
            problems.append("operation %s: %s, expected %s" % (kind, doc["operations"].get(kind, 0), n))
    w, h = doc["board_mm"]
    for r in doc["rows"]:
        if r["operation"] is None:
            problems.append("shape %s has no operation (not cut)" % r["id"])
        elif "+" in r["operation"]:
            problems.append("shape %s is in two operations: %s" % (r["id"], r["operation"]))
        b = r["bounds"]
        if a.within_board and b and not r["hidden"] and (b[0] < -0.01 or b[1] < -0.01 or b[2] > w + 0.01 or b[3] > h + 0.01):
            problems.append("shape %s outside the board: %s" % (r["id"], [round(v, 2) for v in b]))
        if r["operation"] in a.closed and r["open"]:
            problems.append("shape %s (%s) has %s open contour(s)" % (r["id"], r["operation"], r["open"]))
    texts = [r["text"] for r in doc["rows"] if r["text"]]
    for t in a.texts:
        if t not in texts:
            problems.append("text %r missing (have %s)" % (t, texts))
    if a.json:
        sclib.dump(dict(doc, problems=problems))
    else:
        print("%s  board %s x %s mm  kerf %s  title %r" % (doc["file"], w, h, doc["kerf"], doc["title"]))
        print("layers: " + ", ".join("%d %s (%d)%s" % (l["index"], l["name"], l["shapes"], " template" if l["template"] else "")
                                     for l in doc["layers"]))
        print("operations: %s   shapes %d   images %d" % (doc["operations"], doc["shapes"], doc["images"]))
        for r in doc["rows"]:
            b = r["bounds"]
            print("  #%-4s %-10s %-14s contours %-3s open %-3s bounds %s%s%s" % (
                r["id"], r["layer"], r["operation"], r["contours"], r["open"],
                "[%.2f, %.2f, %.2f, %.2f]" % b if b else "-",
                "  text %r" % r["text"] if r["text"] else "", "  HIDDEN" if r["hidden"] else ""))
        for p in problems:
            print("PROBLEM: " + p)
    sys.exit(1 if problems else 0)


def shape_hashes(path):
    doc = sclib.Doc(path)
    return {sid: hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()[:12] for sid, s in doc.shapes.items()}, doc


def cmd_diff(a):
    before, db = shape_hashes(a.before)
    after, da = shape_hashes(a.after)
    out = {"added": sorted(set(after) - set(before)), "removed": sorted(set(before) - set(after)),
           "changed": sorted(k for k in set(before) & set(after) if before[k] != after[k]),
           "board": [db.board, da.board], "kerf": [db.data.get("kerf"), da.data.get("kerf")]}
    out["unchanged"] = len(set(before) & set(after)) - len(out["changed"])
    sclib.dump(out)


def cmd_svg(a):
    counts, size = sclib.svg_counts(a.file)
    sclib.dump({"svg": a.file, "size_mm": size, "paths_by_kind": counts})


def cmd_gcode(a):
    sclib.dump(dict({"gcode": a.file}, **sclib.gcode_summary(a.file)))


def cmd_tiles(a):
    folder, prefix = os.path.split(os.path.abspath(a.prefix))
    rows = []
    for f in sorted(os.listdir(folder)):
        if f.startswith(prefix + "-") and f.endswith(".svg"):
            counts, size = sclib.svg_counts(os.path.join(folder, f))
            rows.append({"file": f, "size_mm": size, "paths": sum(counts.values())})
    sclib.dump({"tiles": len(rows), "sheets": rows})
    sys.exit(0 if rows else 1)


def cmd_render(a):
    with sclib.Session() as s:
        s.call("doc_open", {"path": sclib.absolute(a.file)})
        print(json.dumps(s.call("export_image", {"path": sclib.absolute(a.out), "dpi": a.dpi})))


def cmd_dryrun(a):
    args = ["cut", "--in", a.file, "--model", a.model]
    for flag in ("media", "force", "speed", "mat", "passes", "tool", "holder", "out"):
        v = getattr(a, flag)
        if v is not None:
            args += ["--" + flag, str(v)]
    for layer in a.layer:
        args += ["--layer", layer]
    args += a.extra
    try:
        proc = sclib.run_cli(args, check=False)
    except sclib.ToolError as err:
        sys.exit(str(err))
    lines = proc.stdout.splitlines()
    head = [l for l in lines if not re.match(r"^[A-Z\\!][A-Z0-9,\\!\-]*$|^[A-Z]{1,2}-?\d", l)][:12]
    print("\n".join(head))
    if not a.out:
        print("(%d transcript lines; add --out FILE to keep the byte stream)" % len(lines))
    if proc.returncode:
        print(proc.stderr.strip(), file=sys.stderr)
    sys.exit(proc.returncode)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("doc")
    p.add_argument("file")
    p.add_argument("--shapes", type=int)
    p.add_argument("--op", action="append", default=[], metavar="KIND=N")
    p.add_argument("--closed", action="append", default=[], metavar="KIND")
    p.add_argument("--texts", action="append", default=[])
    p.add_argument("--within-board", action="store_true")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("diff")
    p.add_argument("before")
    p.add_argument("after")
    for name in ("svg", "gcode"):
        sub.add_parser(name).add_argument("file")
    sub.add_parser("tiles").add_argument("prefix")
    p = sub.add_parser("render")
    p.add_argument("file")
    p.add_argument("out")
    p.add_argument("--dpi", type=int, default=150)
    p = sub.add_parser("dryrun")
    p.add_argument("file")
    p.add_argument("--model", required=True)
    for flag in ("media", "force", "speed", "mat", "passes", "tool", "holder", "out"):
        p.add_argument("--" + flag)
    p.add_argument("--layer", action="append", default=[], metavar="NAME:SET")
    a, extra = ap.parse_known_args()
    if extra and a.cmd != "dryrun":
        ap.error("unrecognized arguments: %s" % " ".join(extra))
    a.extra = [e for e in extra if e != "--"]   # further cut flags, e.g. --weld --mirror
    {"doc": cmd_doc, "diff": cmd_diff, "svg": cmd_svg, "gcode": cmd_gcode, "tiles": cmd_tiles,
     "render": cmd_render, "dryrun": cmd_dryrun}[a.cmd](a)


if __name__ == "__main__":
    main()
