"""Shared helpers for the stencilcraft skill scripts (stdlib only, Python 3.9+).

`Session` drives `stencilcraft-cli mcp` over stdio as a minimal JSON-RPC client: one
headless document per process, nothing sent to hardware (the MCP server has no send
method). `Doc` reads a saved .stencilcraft (plain JSON, format version 2) for read-back.
"""
import json
import os
import re
import shutil
import subprocess
import sys

PINNED_VERSION = "0.1.1"
OPERATIONS = ("cut", "kiss-cut", "die-cut", "draw", "score", "engrave", "perforate",
              "print-then-cut", "guide")
# Flags of `stencilcraft-cli cut` that leave the dry run: --device sends to a cutter.
REAL_SEND = re.compile(r"^--device(=|$)")


class ToolError(RuntimeError):
    pass


def cli():
    """Path of stencilcraft-cli, or exit with a hint."""
    path = shutil.which("stencilcraft-cli") or os.path.expanduser("~/.local/bin/stencilcraft-cli")
    if not os.path.isfile(path):
        sys.exit("stencilcraft-cli not found (expected on PATH or in ~/.local/bin)")
    return path


def run_cli(args, check=True):
    """Run stencilcraft-cli (never with --device); return CompletedProcess."""
    if any(REAL_SEND.match(a) for a in args):
        raise ToolError("refusing --device: a real send to a cutter is the person's own step")
    proc = subprocess.run([cli()] + args, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise ToolError("stencilcraft-cli %s failed: %s" % (" ".join(args[:1]), (proc.stderr or proc.stdout).strip()))
    return proc


def absolute(path):
    return os.path.abspath(os.path.expanduser(path))


class Session:
    """One `stencilcraft-cli mcp` process (one headless document)."""

    def __init__(self):
        self.proc = subprocess.Popen([cli(), "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True)
        self.next_id = 0
        self._rpc("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                                 "clientInfo": {"name": "stencilcraft-skill", "version": "1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _send(self, msg):
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()

    def _rpc(self, method, params):
        self.next_id += 1
        self._send({"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params})
        line = self.proc.stdout.readline()
        if not line:
            raise ToolError("stencilcraft-cli mcp exited: %s" % self.proc.stderr.read().strip())
        reply = json.loads(line)
        if "error" in reply:
            raise ToolError("%s: %s" % (method, reply["error"].get("message", reply["error"])))
        return reply["result"]

    def tools(self):
        return self._rpc("tools/list", {})["tools"]

    def call(self, tool, args=None, check=True):
        """Call a tool; return its JSON result (or text). Raise ToolError on isError."""
        res = self._rpc("tools/call", {"name": tool, "arguments": args or {}})
        text = "\n".join(c.get("text", "") for c in res.get("content", []))
        if res.get("isError"):
            if check:
                raise ToolError("%s: %s" % (tool, text))
            return {"error": text}
        try:
            return json.loads(text)
        except ValueError:
            return text

    def command(self, name, params=None, check=True):
        return self.call("command_execute", {"command": name, "params": params or {}}, check=check)

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def result_ids(result):
    """Shape ids a command answered with (ShapeAdded, ShapesAdded, ShapesEdited, ...)."""
    found = []

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "id" and isinstance(value, int):
                    found.append(value)
                elif key == "ids" and isinstance(value, list):
                    found.extend(v for v in value if isinstance(v, int))
                else:
                    walk(value)
    walk(result if isinstance(result, dict) else {})
    return found


# ---------- read-back of a saved document ----------

def _points(seg):
    if isinstance(seg, str):
        return []
    (kind, val), = seg.items()
    vals = val if isinstance(val, list) else [val]
    return [(p["x"], p["y"]) for p in vals]


def contours(path):
    """[(closed, [points…])] of one shape path (control points included)."""
    out, cur, closed = [], None, False
    for seg in path:
        if seg == "ClosePath":
            if cur is not None:
                out.append((True, cur))
            cur = None
            continue
        (kind, _), = seg.items()
        if kind == "MoveTo":
            if cur:
                out.append((False, cur))
            cur = _points(seg)
        elif cur is not None:
            cur.extend(_points(seg))
    if cur:
        out.append((False, cur))
    return out


def bounds(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


class Doc:
    """A saved .stencilcraft read as JSON."""

    def __init__(self, path):
        self.path = path
        with open(path, encoding="utf-8") as fh:
            self.data = json.load(fh)
        self.board = (self.data["board"]["width_mm"], self.data["board"]["height_mm"])
        self.shapes = {s["id"]: s for s in self.data.get("shapes", [])}
        self.layers = self.data.get("layers", [])
        self.operations = self.data.get("operations", [])

    def layer_of(self, sid):
        for i, layer in enumerate(self.layers):
            if sid in (layer.get("members") or []):
                return i, layer["name"]
        return None, None

    def operations_of(self, sid):
        """[(kind, name)] of every operation the shape belongs to (normally exactly one)."""
        return [(op["kind"], op["name"]) for op in self.operations if sid in (op.get("members") or [])]

    def shape_report(self, sid):
        shape = self.shapes[sid]
        cs = contours(shape.get("path", []))
        pts = [p for _, ps in cs for p in ps]
        prod = shape.get("production") or {}
        text = shape.get("text")
        ops = self.operations_of(sid)
        return {
            "id": sid,
            "layer": self.layer_of(sid)[1],
            "operation": ops[0][0] if len(ops) == 1 else ("+".join(k for k, _ in ops) or None),
            "operation_names": [n for _, n in ops],
            "contours": len(cs),
            "open": sum(1 for c, _ in cs if not c),
            "bounds": bounds(pts),
            "text": text.get("text") if isinstance(text, dict) else None,
            "hidden": bool(shape.get("hidden")),
            "production": {k: (v if not isinstance(v, (dict, list)) else
                               (v.get("kind", {}).get("kind", "group") if k == "group" and isinstance(v, dict) else "…"))
                           for k, v in prod.items() if v not in (None, [], {}, False)},
        }

    def summary(self):
        rows = [self.shape_report(sid) for sid in sorted(self.shapes)]
        ops = {}
        for op in self.operations:
            members = [m for m in (op.get("members") or []) if m in self.shapes]
            if members:
                ops.setdefault(op["kind"], 0)
                ops[op["kind"]] += len(members)
        return {
            "file": self.path,
            "board_mm": [round(v, 3) for v in self.board],
            "kerf": self.data.get("kerf"),
            "title": (self.data.get("meta") or {}).get("title"),
            "layers": [{"index": i, "name": l["name"], "shapes": len(l.get("members") or []),
                        "visible": l.get("visible", True), "template": bool(l.get("template"))}
                       for i, l in enumerate(self.layers)],
            "operations": ops,
            "shapes": len(rows),
            "images": len(self.data.get("images", [])),
            "rows": rows,
        }


def repair_memberships(session, path):
    """Save to path; give every shape that sits in two operations only its non-cut one.

    In 0.1.1 shape-adding commands (generate_*, text_add, shapes_offset, shape.add-*) also
    add earlier shapes to a cut operation, so a score or pen line would be cut through.
    Returns a log line per repaired shape; the document is saved again when anything changed."""
    session.call("doc_save", {"path": path})
    doc, log = Doc(path), []
    for sid in sorted(doc.shapes):
        kinds = [k for k, _ in doc.operations_of(sid)]
        if len(kinds) > 1:
            keep = next((k for k in kinds if k != "cut"), kinds[0])
            session.call("shapes_set_production", {"ids": [sid], "operation": keep})
            log.append("repaired shape %s: was in %s, now %s only" % (sid, "+".join(kinds), keep))
    if log:
        session.call("doc_save", {"path": path})
    return log


def svg_counts(path):
    """{data-kind: path count} of an exported SVG (production export groups by operation)."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    counts, kind = {}, None
    for m in re.finditer(r"<g\b[^>]*?data-kind=\"([^\"]+)\"|<path\b[^>]*?(?:data-kind=\"([^\"]+)\")?[^>]*>|</g>", text):
        if m.group(0).startswith("<g"):
            kind = m.group(1)
        elif m.group(0) == "</g>":
            kind = None
        else:
            k = m.group(2) or kind or "?"
            counts[k] = counts.get(k, 0) + 1
    size = re.search(r'<svg[^>]*width="([\d.]+)mm"[^>]*height="([\d.]+)mm"', text)
    return counts, (float(size.group(1)), float(size.group(2))) if size else None


def gcode_summary(path):
    """Operations, cutting moves and S power values of a G-code export."""
    ops, g1, powers, xs, ys = [], 0, set(), [], []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("; operation"):
                ops.append(line[len("; operation"):].strip())
            if line.startswith("G1"):
                g1 += 1
            for s in re.findall(r"\bM[34] S(\d+)", line):
                if s != "0":
                    powers.add(int(s))
            mx = re.search(r"X(-?[\d.]+)", line)
            my = re.search(r"Y(-?[\d.]+)", line)
            if line.startswith(("G0", "G1")) and mx and my:
                xs.append(float(mx.group(1)))
                ys.append(float(my.group(1)))
    return {"operations": ops, "cut_moves": g1, "powers": sorted(powers),
            "extent": [min(xs), min(ys), max(xs), max(ys)] if xs else None}


def dump(obj):
    print(json.dumps(obj, indent=1, ensure_ascii=False))
