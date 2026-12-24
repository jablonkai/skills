#!/usr/bin/env python3
"""Run a list of StencilCraft MCP tool calls in one headless session (edit an existing file).

    sc_session.py steps.json [--open IN.stencilcraft|IN.studio] [--save OUT.stencilcraft]
    sc_session.py --open IN.stencilcraft --save OUT.stencilcraft --step TOOL '{"json":"args"}' ...

steps.json is a list of {"tool": NAME, "args": {...}, "as": "label"} (or [NAME, {...}] pairs).
A command without a dedicated tool is {"tool": "command_execute", "args": {"command":
"shape.add-star", "params": {...}}} or the shorthand {"command": "shape.add-star", "params": {...}}.
In args, "$label" is replaced by the ids that step answered (a list element expands to all of
them, a scalar takes the first), "$1" by step 1's ids, "$all" by every selectable shape.

Before saving, every shape that ended up in two operations keeps only its non-cut one (the
0.1.1 sweep: shape-adding commands also add earlier shapes to the cut operation).
Stops at the first refused step (nothing after it runs) and does not save then. With --save
the document is saved, reopened in a fresh session (an in-session make-compound otherwise
leaves a stale member that breaks exports) and summarised. Export steps listed after --save
work on the reopened copy: pass them with --then-export FILE.(svg|dxf|pdf|png|gcode).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sclib  # noqa: E402

EXPORT_TOOL = {".svg": "export_svg", ".dxf": "export_dxf", ".pdf": "export_pdf", ".png": "export_image",
               ".jpg": "export_image", ".jpeg": "export_image", ".gcode": "export_gcode"}


def normalise(step):
    if isinstance(step, list):
        return {"tool": step[0], "args": step[1] if len(step) > 1 else {}}
    if "command" in step and "tool" not in step:
        return {"tool": "command_execute", "args": {"command": step["command"], "params": step.get("params", {})},
                "as": step.get("as")}
    return step


LIST_KEYS = ("ids", "shape_ids", "image_ids")  # "$x" there means every id of x


def substitute(value, labels, s):
    def ids_for(token):
        key = token[1:]
        if key == "all":
            return s.call("select_all")["Selection"]["ids"]
        if key not in labels:
            raise sclib.ToolError("unknown reference %s (known: %s)" % (token, ", ".join(sorted(labels))))
        return labels[key]
    if isinstance(value, str) and value.startswith("$") and len(value) > 1:
        ids = ids_for(value)
        return ids[0] if ids else None
    if isinstance(value, list):
        out = []
        for v in value:
            if isinstance(v, str) and v.startswith("$") and len(v) > 1:
                out.extend(ids_for(v))
            else:
                out.append(substitute(v, labels, s))
        return out
    if isinstance(value, dict):
        return {k: substitute([v] if k in LIST_KEYS and isinstance(v, str) else v, labels, s)
                for k, v in value.items()}
    return value


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("steps", nargs="?", help="JSON file with the steps")
    ap.add_argument("--open", help="document to start from (else an empty 100 x 150 mm board)")
    ap.add_argument("--save", help="save the result here (.stencilcraft)")
    ap.add_argument("--step", nargs=2, action="append", metavar=("TOOL", "JSON"), default=[],
                    help="one step inline (repeatable, runs after the file's steps)")
    ap.add_argument("--then-export", action="append", default=[], metavar="FILE",
                    help="after saving, export the reopened document to FILE (by extension)")
    ap.add_argument("--no-repair", action="store_true",
                    help="keep shapes that landed in two operations as they are (default: repair)")
    ap.add_argument("--dpi", type=int, default=150, help="dpi for PNG/JPEG exports")
    a = ap.parse_args()
    if a.open and a.save and os.path.realpath(a.open) == os.path.realpath(a.save):
        sys.exit("--save would overwrite --open: write a new file and compare first")
    steps = []
    if a.steps:
        with open(a.steps, encoding="utf-8") as fh:
            steps = json.load(fh)
    steps += [{"tool": t, "args": json.loads(j)} for t, j in a.step]
    steps = [normalise(st) for st in steps]
    labels = {}
    with sclib.Session() as s:
        if a.open:
            print(json.dumps({"open": s.call("doc_open", {"path": sclib.absolute(a.open)})}))
        for n, st in enumerate(steps, 1):
            try:
                args = substitute(st.get("args", {}), labels, s)
                result = s.call(st["tool"], args)
            except sclib.ToolError as err:
                print(json.dumps({"step": n, "tool": st["tool"], "error": str(err)}))
                sys.exit("step %d refused; nothing saved" % n)
            ids = sclib.result_ids(result) if isinstance(result, (dict, list)) else []
            labels[str(n)] = ids
            if st.get("as"):
                labels[st["as"]] = ids
            print(json.dumps({"step": n, "tool": st["tool"], "result": result}, ensure_ascii=False)[:4000])
        if a.save:
            out = sclib.absolute(a.save)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            if a.no_repair:
                s.call("doc_save", {"path": out})
            else:
                for line in sclib.repair_memberships(s, out):
                    print(json.dumps({"repair": line}))
    if a.save:
        with sclib.Session() as s:
            s.call("doc_open", {"path": out})
            for target in a.then_export:
                path = sclib.absolute(target)
                tool = EXPORT_TOOL.get(os.path.splitext(path)[1].lower())
                if not tool:
                    sys.exit("cannot export to %s" % target)
                args = {"path": path}
                if tool == "export_image":
                    args["dpi"] = a.dpi
                print(json.dumps({"export": s.call(tool, args)}))
        doc = sclib.Doc(out).summary()
        doc.pop("rows")
        print(json.dumps({"saved": doc}, ensure_ascii=False))


if __name__ == "__main__":
    main()
