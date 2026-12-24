#!/usr/bin/env python3
"""Build a StencilCraft document from a JSON spec, export it, and read it back.

    sc_build.py spec.json [--dry-plan] [--out-dir DIR]

Spec (all lengths mm, y grows DOWN the board; paths in the spec are relative to the spec file
unless absolute):

{
  "board": {"width_mm": 300, "height_mm": 300},       # or "template": {"id": "card", "params": {}}
  "page": {"preset": "mat-12x12", "media": "vinyl"},   # optional page_set on page 0
  "title": "Shop decal", "notes": "…",
  "layers": [{"name": "Cut", "operation": "cut"}, {"name": "Fold", "operation": "score"}],
  "items": [
    {"name": "outline", "rect": [x, y, w, h], "radius": 3, "layer": "Cut"},
    {"name": "hole", "ellipse": [x, y, w, h], "layer": "Cut"},
    {"polygon": {"cx":50, "cy":50, "radius":20, "sides":6}, "layer": "Cut"},
    {"star": {"cx":50, "cy":50, "radius":20, "inner_radius":8, "points":5}, "layer": "Cut"},
    {"path": [[x,y], [x,y]], "closed": false, "layer": "Fold"},
    {"score_line": [x0, y0, x1, y1], "layer": "Fold"},
    {"text": {"text": "HELLO", "font": {"family": "Helvetica", "style": "Bold"}, "size": 48,
              "x": 20, "y": 80, "alignment": "left", "weld": true}, "layer": "Cut"},
    {"generate": {"kind": "heart"}, "box": [x, y, w, h], "layer": "Cut"},
    {"import": "logo.svg", "fit_to_page": false, "layer": "Cut"},
    {"trace": "photo.png", "options": {"threshold": 50}, "dpi": 96, "keep_image": false, "layer": "Cut"},
    {"name": "weed", "tool": "generate_weed", "args": {"ids": ["$outline"], "margin_mm": 5}, "layer": "Cut"}
  ],
  "kerf_mm": 0.2,
  "save": "out/decal.stencilcraft",
  "exports": ["out/decal.svg", "out/decal.dxf", "out/decal.pdf", {"png": "out/decal.png", "dpi": 150},
              {"gcode": "out/decal.gcode", "feed": 1200, "power": 600},
              {"tiles": "out/tiles/poster", "sheet": [210, 297], "overlap": 10, "marks": true,
               "bounds": "page"},
              {"tile_preview": "out/tiles.svg", "sheet": [210, 297], "overlap": 10},
              {"dry_run": {"model": "cameo-4", "media": "vinyl", "layers": [{"layer": "Fold", "holder": 2}]},
               "transcript": "out/job.txt", "stream": "out/job.bin"},
              {"print_sheet": "out/sheet.pdf"}],
  "expect": {"shapes": 5, "operations": {"cut": 4, "score": 1}, "within_board": true,
             "closed": ["cut"], "texts": ["HELLO"]}
}

Every item may also add "fit": {"width_mm": W} or {"height_mm": H} (uniform scale of the
real outline: for text, H is the measured height, so capitals get exactly H) and "align":
{"left"|"center_x"|"right": X, "top"|"center_y"|"bottom": Y, "below"|"above": ["$other", gap_mm]}
(moves the measured bounds: centred text lands exactly, side bearings included).
A tiles or tile_preview export may add "bounds": "artwork" to tile the visible shapes, on or off
the board, instead of the page (the default).
A gcode export may add "flip_y": true for machines whose origin is bottom-left (the file is
y-down; the flip mirrors the design about its own centre for the export only).

Every item may add "layer" (a spec layer name: the shapes move there and take its operation),
"operation" (one of cut, kiss-cut, die-cut, draw, score, engrave, perforate, print-then-cut,
guide), "line_color"/"fill_color"/"material", "hidden": true, and "name" (refer to its ids as
"$name" in later "args"; "$all" is every selectable shape). New shapes otherwise land on the
TOP layer, so with "layers" in the spec every shape item must name its layer.

The document is saved, then reopened in a fresh session for the exports (an in-session
make-compound leaves a stale operation member that makes exports fail). The read-back checks
"expect", that exports exist, and that a dry run names every non-cut layer (otherwise score and
draw lines are cut with the blade). Exit 0 only when every check passes. Nothing is ever sent
to a cutter.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sclib  # noqa: E402

SHAPE_KEYS = ("rect", "ellipse", "polygon", "star", "path", "score_line", "text", "generate",
              "import", "trace", "tool")
CUTTING = {"cut", "kiss-cut", "die-cut", "perforate", "print-then-cut"}


class SpecError(ValueError):
    pass


def resolve(base, path):
    return sclib.absolute(path if os.path.isabs(os.path.expanduser(path)) else os.path.join(base, path))


def kind_of(item):
    kinds = [k for k in SHAPE_KEYS if k in item]
    if len(kinds) != 1:
        raise SpecError("item needs exactly one of %s: %s" % ("/".join(SHAPE_KEYS), json.dumps(item)[:120]))
    return kinds[0]


def validate(spec):
    if "board" not in spec and "template" not in spec:
        raise SpecError("spec needs board {width_mm, height_mm} or template {id, params}")
    if not spec.get("save"):
        raise SpecError('spec needs "save": the .stencilcraft path')
    layer_names = [l["name"] for l in spec.get("layers", [])]
    for layer in spec.get("layers", []):
        if layer.get("operation") and layer["operation"] not in sclib.OPERATIONS:
            raise SpecError("layer %s: unknown operation %s" % (layer["name"], layer["operation"]))
    names = set()
    for item in spec.get("items", []):
        kind = kind_of(item)
        if item.get("layer") and item["layer"] not in layer_names:
            raise SpecError("item %s: layer %r is not in spec layers %s" % (item.get("name", kind), item["layer"], layer_names))
        if layer_names and kind != "tool" and not item.get("layer"):
            raise SpecError("item %s: name its layer (new shapes otherwise land on the top layer, %r)"
                            % (item.get("name", kind), layer_names[-1]))
        if item.get("operation") and item["operation"] not in sclib.OPERATIONS:
            raise SpecError("item %s: unknown operation %s" % (item.get("name", kind), item["operation"]))
        if item.get("name"):
            if item["name"] in names or item["name"] == "all":
                raise SpecError("duplicate item name %s" % item["name"])
            names.add(item["name"])


LIST_KEYS = ("ids", "shape_ids", "image_ids")  # "$x" there means every id of x


def substitute(value, named, session):
    """Replace "$name" with ids: a list element expands to all ids, a scalar to the first."""
    def ids_for(token):
        key = token[1:]
        if key == "all":
            return session.call("select_all")["Selection"]["ids"]
        if key not in named:
            raise SpecError("unknown reference %s (known: %s)" % (token, ", ".join(sorted(named)) or "none"))
        return named[key]
    if isinstance(value, str) and value.startswith("$"):
        ids = ids_for(value)
        return ids[0] if ids else None
    if isinstance(value, list):
        out = []
        for v in value:
            if isinstance(v, str) and v.startswith("$"):
                out.extend(ids_for(v))
            else:
                out.append(substitute(v, named, session))
        return out
    if isinstance(value, dict):
        return {k: substitute([v] if k in LIST_KEYS and isinstance(v, str) else v, named, session)
                for k, v in value.items()}
    return value


def make_item(s, item, base):
    """Create one item; return the shape ids it added or changed."""
    kind = kind_of(item)
    if kind == "rect":
        x, y, w, h = item["rect"]
        if item.get("radius"):
            r = s.command("shape.add-rounded-rect", {"x": x, "y": y, "width": w, "height": h, "radius": item["radius"]})
        else:
            r = s.command("shape.add-rect", {"x": x, "y": y, "width": w, "height": h})
    elif kind == "ellipse":
        x, y, w, h = item["ellipse"]
        r = s.command("shape.add-ellipse", {"x": x, "y": y, "width": w, "height": h})
    elif kind == "polygon":
        p = dict({"rotation": 0}, **item["polygon"])
        r = s.command("shape.add-polygon", p)
    elif kind == "star":
        p = dict({"rotation": 0}, **item["star"])
        r = s.command("shape.add-star", p)
    elif kind == "path":
        pts = item["path"]
        segs = [{"MoveTo": {"x": pts[0][0], "y": pts[0][1]}}] + [{"LineTo": {"x": x, "y": y}} for x, y in pts[1:]]
        if item.get("closed"):
            segs.append("ClosePath")
        r = s.command("shape.add-path", {"path": segs, "style": item.get("style", "cut")})
    elif kind == "score_line":
        x0, y0, x1, y1 = item["score_line"]
        args = {"x0": x0, "y0": y0, "x1": x1, "y1": y1}
        args.update({k: item[k] for k in ("tip", "passes") if k in item})
        r = s.call("generate_score_line", args)
    elif kind == "text":
        r = s.call("text_add", item["text"])
    elif kind == "generate":
        x, y, w, h = item["box"]
        r = s.call("generate_shape", {"shape": item["generate"], "x": x, "y": y, "width": w, "height": h})
    elif kind == "import":
        args = {"path": resolve(base, item["import"])}
        args.update({k: item[k] for k in ("fit_to_page", "join", "join_tolerance", "dpi") if k in item})
        r = s.call("import_file", args)
        return r.get("shapes", [])
    elif kind == "trace":
        args = {"path": resolve(base, item["trace"]), "dpi": item.get("dpi", 96)}
        placed = s.call("import_file", args)
        if not placed.get("images"):
            raise SpecError("trace %s: not placed as an image" % item["trace"])
        image = placed["images"][0]
        if item.get("fit_board"):
            s.call("image_fit_board", {"id": image})
        targs = {"id": image}
        if item.get("options"):
            targs["options"] = item["options"]
        if item.get("style"):
            targs["style"] = item["style"]
        r = s.call("image_trace", targs)
        if not item.get("keep_image"):
            s.call("image_remove", {"id": image})
    else:  # tool
        r = s.call(item["tool"], item.get("args", {}))
        item["_added"] = isinstance(r, dict) and any(k in r for k in ("ShapeAdded", "ShapesAdded"))
        return sclib.result_ids(r) if isinstance(r, (dict, list)) else []
    return sclib.result_ids(r)


REOPEN_AFTER = ("shapes_make_compound",)   # leaves a stale operation member until reopened


def refresh(s, out):
    """Save and reopen: clears the stale member make-compound leaves behind (0.1.1)."""
    os.makedirs(os.path.dirname(out), exist_ok=True)
    s.call("doc_save", {"path": out})
    s.call("doc_open", {"path": out})


def dims(s, ids):
    d = s.call("query_dimensions", {"ids": ids})["Document"]["Dimensions"]
    return d["x"], d["y"], d["width"], d["height"]


def resolve_align(align, named, s):
    """Resolve the "$name" in below/above without splicing it into the [ref, gap] pair."""
    if not align:
        return None
    out = dict(align)
    for key in ("below", "above"):
        if key in out:
            ref, gap = out[key]
            ids = substitute({"ids": ref}, named, s)["ids"]
            out[key] = [ids if isinstance(ids, list) else [ids], gap]
    return out


def place(s, ids, fit, align):
    """Scale ids uniformly to fit {width_mm|height_mm}, then move their real bounds so that
    align {left|center_x|right, top|center_y|bottom} hit the given mm (or below/above: [id-ref, gap])."""
    x, y, w, h = dims(s, ids)
    if fit:
        f = fit["width_mm"] / w if "width_mm" in fit else fit["height_mm"] / h
        s.call("transform_each", {"ids": ids, "scale_x": f, "scale_y": f})
        x, y, w, h = dims(s, ids)
    dx = dy = 0.0
    for key, val in (align or {}).items():
        if key in ("below", "above"):        # [ids of the other part, gap_mm]
            ox, oy, ow, oh = dims(s, val[0] if isinstance(val[0], list) else [val[0]])
            dy = (oy + oh + val[1]) - y if key == "below" else (oy - val[1]) - (y + h)
        elif key == "left": dx = val - x
        elif key == "center_x": dx = val - (x + w / 2)
        elif key == "right": dx = val - (x + w)
        elif key == "top": dy = val - y
        elif key == "center_y": dy = val - (y + h / 2)
        elif key == "bottom": dy = val - (y + h)
        else:
            raise SpecError("align: unknown key %s" % key)
    if dx or dy:
        s.call("transform_each", {"ids": ids, "dx_mm": dx, "dy_mm": dy})
    x, y, w, h = dims(s, ids)
    return "placed %s: x %.2f y %.2f w %.2f h %.2f" % (ids, x, y, w, h)


def build(spec, base):
    """Run the spec in one session; return (named ids, log)."""
    named, log = {}, []
    with sclib.Session() as s:
        if "template" in spec:
            t = spec["template"]
            s.call("document_new_from_template", {"template": t["id"], "params": t.get("params", {})})
        else:
            b = spec["board"]
            s.command("document.new", {"width_mm": b["width_mm"], "height_mm": b["height_mm"]})
        # document.new and templates keep the previous kerf: start from zero.
        s.call("kerf_apply", {"width_mm": 0})
        if spec.get("page"):
            s.call("page_set", dict({"index": 0}, **spec["page"]))
        layer_index = {}
        if spec.get("layers"):
            before = s.call("doc_summary")["layers"]
            for layer in spec["layers"]:
                params = {"name": layer["name"]}
                if layer.get("operation"):
                    params["operation"] = layer["operation"]
                s.command("layer.add", params)
            if "template" not in spec and before == 1:
                s.command("layer.remove", {"index": 0})   # the empty default layer
                offset = 0
            else:
                offset = before
            layer_index = {l["name"]: offset + i for i, l in enumerate(spec["layers"])}
        seats = []   # (ids, layer index or None, production dict)
        for item in spec.get("items", []):
            args_item = substitute(item, named, s) if item.get("tool") else item
            ids = make_item(s, args_item, base)
            if item.get("tool") in REOPEN_AFTER:
                refresh(s, resolve(base, spec["save"]))
            if ids and (item.get("fit") or item.get("align")):
                log.append(place(s, ids, item.get("fit"), resolve_align(item.get("align"), named, s)))
            label = item.get("name") or kind_of(item)
            if item.get("layer") and ids:
                s.call("shapes_move_to_layer", {"ids": ids, "layer": layer_index[item["layer"]]})
            prod = {k: item[k] for k in ("operation", "line_color", "fill_color", "material") if k in item}
            if prod and ids:
                s.call("shapes_set_production", dict({"ids": ids}, **prod))
            if ids and (item.get("layer") or prod):
                seats.append((ids, layer_index.get(item.get("layer")), prod))
            if item.get("hidden") and ids:
                s.call("shapes_set_hidden", {"ids": ids, "hidden": True})
            if item.get("name"):
                named[item["name"]] = ids
            if item.get("tool") and args_item.get("_added") and spec.get("layers") and not item.get("layer"):
                log.append("warning: %s added %s with no layer named: they are on the top layer" % (label, ids))
            log.append("%s -> %s" % (label, ids))
        out = resolve(base, spec["save"])
        os.makedirs(os.path.dirname(out), exist_ok=True)
        log.extend(reseat(s, seats, out))
        if spec.get("kerf_mm") is not None:
            s.call("kerf_apply", {"width_mm": spec["kerf_mm"]})
        meta = {k: spec[k] for k in ("title", "notes") if k in spec}
        if meta:
            s.call("document_set_meta", meta)
        s.call("doc_save", {"path": out})
    return named, log


def reseat(s, seats, out):
    """Undo the 0.1.1 sweep: shape-adding commands (generate_*, text_add, shapes_offset, …) also
    add earlier shapes to the cut operation. Move each placed shape to its layer again, re-apply
    explicit operations, then give any shape still in two operations its non-cut one."""
    log = []
    s.call("doc_save", {"path": out})
    existing = set(sclib.Doc(out).shapes)   # ids consumed by weld/pathfinder are gone
    for ids, layer, prod in seats:
        live = [i for i in ids if i in existing]
        if not live:
            continue
        if layer is not None:
            s.call("shapes_move_to_layer", {"ids": live, "layer": layer})
        if prod:
            s.call("shapes_set_production", dict({"ids": live}, **prod))
    log.extend(sclib.repair_memberships(s, out))
    return log


def export_all(spec, base, doc):
    """Reopen the saved file and run every export; return (results, problems)."""
    results, problems = [], []
    if not spec.get("exports"):
        return results, problems
    with sclib.Session() as s:
        s.call("doc_open", {"path": resolve(base, spec["save"])})
        for ex in spec["exports"]:
            if isinstance(ex, str):
                ex = {os.path.splitext(ex)[1].lstrip(".").lower(): ex}
            key = next(k for k in ex if k in ("svg", "dxf", "pdf", "png", "jpg", "jpeg", "gcode", "tiles",
                                             "tile_preview", "dry_run", "print_sheet"))
            try:
                results.append(export_one(s, key, ex, base, doc, problems, spec))
            except sclib.ToolError as err:
                problems.append("export %s failed: %s" % (key, err))
    return results, problems


def export_one(s, key, ex, base, doc, problems, spec=None):
    if key in ("svg", "dxf", "pdf", "png", "jpg", "jpeg", "gcode", "tile_preview", "print_sheet", "tiles"):
        path = resolve(base, ex[key])
        os.makedirs(os.path.dirname(path), exist_ok=True)
    if key == "svg":
        s.call("export_svg", {"path": path, "artwork": bool(ex.get("artwork"))})
        counts, size = sclib.svg_counts(path)
        return {"svg": path, "paths_by_kind": counts, "size_mm": size}
    if key == "dxf":
        s.call("export_dxf", {"path": path})
        return {"dxf": path, "bytes": os.path.getsize(path)}
    if key == "pdf":
        s.call("export_pdf", {"path": path})
        return {"pdf": path, "bytes": os.path.getsize(path)}
    if key in ("png", "jpg", "jpeg"):
        s.call("export_image", {"path": path, "dpi": ex.get("dpi", 150)})
        return {key: path, "dpi": ex.get("dpi", 150)}
    if key == "gcode":
        args = {"path": path}
        args.update({k: ex[k] for k in ("feed", "power", "engrave_power", "passes", "ramp", "mode") if k in ex})
        flipped = False
        if ex.get("flip_y"):   # y-up machines: mirror about the design's own centre, then undo
            ids = s.call("select_all")["Selection"]["ids"]
            s.call("transform_each", {"ids": ids, "scale_y": -1})
            flipped = True
        r = s.call("export_gcode", args)
        if flipped:   # flip back (edit.undo refuses a params object)
            s.call("transform_each", {"ids": ids, "scale_y": -1})
        summary = sclib.gcode_summary(path)
        if summary["cut_moves"] == 0:
            problems.append("gcode: no cutting moves (every operation skipped? %s)" % r.get("warnings"))
        return dict({"gcode": path, "flip_y": flipped, "warnings": r.get("warnings", [])}, **summary)
    if key in ("tiles", "tile_preview"):
        w, h = ex["sheet"]
        args = {"path": path, "sheet_w": w, "sheet_h": h, "overlap": ex.get("overlap", 0)}
        if "marks" in ex:
            args["marks"] = bool(ex["marks"])
        if "bounds" in ex:
            args["bounds"] = ex["bounds"]
        if key == "tile_preview":
            args.update({k: ex[k] for k in ("columns", "scale") if k in ex})
        r = s.call("tile_run" if key == "tiles" else "tile_preview", args)
        out = {key: path, "tiles": r.get("tiles"), "warnings": r.get("warnings", [])}
        if key == "tiles":
            folder, prefix = os.path.split(path)
            files = sorted(f for f in os.listdir(folder) if f.startswith(prefix + "-") and f.endswith(".svg"))
            out["files"] = files
            if len(files) != r.get("tiles"):
                problems.append("tiles: %s files on disk, %s reported" % (len(files), r.get("tiles")))
        return out
    if key == "print_sheet":
        args = {"path": path, "format": ex.get("format", "pdf" if path.endswith(".pdf") else "png")}
        args.update({k: ex[k] for k in ("dpi", "bleed", "bleed_mm", "mats") if k in ex})
        s.call("export_print_sheet", args)
        return {"print_sheet": path}
    # dry_run
    args = dict(ex["dry_run"])
    preset = ((spec or {}).get("page") or {}).get("preset", "")
    if "mat" not in args and preset.startswith("mat-"):   # the cutter default is 12x24
        args["mat"] = preset[4:]
    if ex.get("stream"):
        args["path"] = resolve(base, ex["stream"])
        os.makedirs(os.path.dirname(args["path"]), exist_ok=True)
    named_layers = {l.get("layer") for l in args.get("layers", [])}
    for layer in doc["layers"]:
        kinds = {r["operation"] for r in doc["rows"] if r["layer"] == layer["name"]}
        non_cut = kinds - CUTTING - {None}
        if layer["shapes"] and non_cut and layer["name"] not in named_layers and not ex.get("allow_merge"):
            problems.append("dry run: layer %r holds %s shapes but has no `layers` entry: they would be "
                            "cut with the blade (give it holder/pen settings or skip)" % (layer["name"], "/".join(sorted(non_cut))))
    r = s.call("machine_dry_run", args)
    if ex.get("transcript"):
        tpath = resolve(base, ex["transcript"])
        os.makedirs(os.path.dirname(tpath), exist_ok=True)
        with open(tpath, "w", encoding="utf-8") as fh:
            fh.write("\n".join(r.get("transcript", [])) + "\n")
    if r.get("truncated"):
        problems.append("dry run transcript truncated at 5000 commands (the stream file is complete)")
    return {"dry_run": r.get("model"), "protocol": r.get("protocol"), "bbox_mm": r.get("bbox_mm"),
            "operations": r.get("operations"), "commands": r.get("commands"), "stream": r.get("path"),
            "transcript": ex.get("transcript")}


def check(spec, doc):
    exp, problems = spec.get("expect", {}), []
    rows = doc["rows"]
    if "shapes" in exp and doc["shapes"] != exp["shapes"]:
        problems.append("shapes: %s, expected %s" % (doc["shapes"], exp["shapes"]))
    for kind, n in exp.get("operations", {}).items():
        if doc["operations"].get(kind, 0) != n:
            problems.append("operation %s: %s shapes, expected %s" % (kind, doc["operations"].get(kind, 0), n))
    if exp.get("within_board", True):
        w, h = doc["board_mm"]
        for r in rows:
            b = r["bounds"]
            if b and not r["hidden"] and (b[0] < -0.01 or b[1] < -0.01 or b[2] > w + 0.01 or b[3] > h + 0.01):
                problems.append("shape %s (%s) at %s is outside the %sx%s board" % (r["id"], r["operation"], [round(v, 2) for v in b], w, h))
    for kind in exp.get("closed", []):
        for r in rows:
            if r["operation"] == kind and r["open"]:
                problems.append("shape %s (%s) has %s open contour(s)" % (r["id"], kind, r["open"]))
    texts = [r["text"] for r in rows if r["text"]]
    for t in exp.get("texts", []):
        if t not in texts:
            problems.append("text %r not found (texts: %s)" % (t, texts))
    doubled = [r["id"] for r in rows if r["operation"] and "+" in r["operation"]]
    if doubled:
        problems.append("shapes %s belong to two operations (cut twice, or a score cut through)" % doubled)
    unassigned = [r["id"] for r in rows if r["operation"] is None]
    if unassigned:
        problems.append("shapes %s have no operation: they are not cut" % unassigned)
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--dry-plan", action="store_true", help="validate the spec and print the plan only")
    ap.add_argument("--quiet", action="store_true", help="omit per-shape rows from the report")
    a = ap.parse_args()
    base = os.path.dirname(sclib.absolute(a.spec))
    with open(a.spec, encoding="utf-8") as fh:
        spec = json.load(fh)
    try:
        validate(spec)
    except SpecError as err:
        sys.exit("spec error: %s" % err)
    if a.dry_plan:
        sclib.dump({"save": resolve(base, spec["save"]), "layers": spec.get("layers", []),
                    "items": [i.get("name") or kind_of(i) for i in spec.get("items", [])],
                    "exports": spec.get("exports", [])})
        return
    try:
        named, log = build(spec, base)
    except (sclib.ToolError, SpecError) as err:
        sys.exit("build failed (nothing exported): %s" % err)
    doc = sclib.Doc(resolve(base, spec["save"])).summary()
    exports, export_problems = export_all(spec, base, doc)
    problems = check(spec, doc) + export_problems
    report = {"saved": doc["file"], "log": log, "named": named, "document": doc, "exports": exports,
              "problems": problems, "ok": not problems}
    if a.quiet:
        report["document"] = {k: v for k, v in doc.items() if k != "rows"}
    sclib.dump(report)
    sys.exit(0 if not problems else 1)


if __name__ == "__main__":
    main()
