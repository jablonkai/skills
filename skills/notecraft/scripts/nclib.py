"""Shared helpers for the notecraft skill scripts (stdlib only, Python 3.9+).

Every call names the notebooks folder explicitly: `--notebooks DIR` on the command line,
else NOTECRAFT_NOTEBOOKS. Without either, notecraft-cli falls back to the person's own
folder (~/Documents/NoteCraft), so the scripts refuse to guess.

`Session` drives `notecraft-cli mcp --notebooks DIR` over stdio as a minimal JSON-RPC
client. One session is one process: commands that keep state between calls
(export.prepare) only work inside one. Since 0.0.43 a session is confined to the notebooks
folder; `Session.run` sends the commands that take a path elsewhere to `notecraft-cli run`.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

PINNED_VERSION = "0.0.43"
REAL_FOLDER = os.path.realpath(os.path.expanduser("~/Documents/NoteCraft"))
TREE_LINE = re.compile(r"^( *)(.*?)  \[([a-z-]+)(?:, (html|md))?\]  (\S.*)$")
# Commands an MCP session refuses since 0.0.43 ("takes a path outside the notebooks folder and
# needs the local NoteCraft window"), even for a path inside it. The local command line may run them.
HOST_PATH = {"backup.now", "backup.list", "backup.restore", "calendar.events", "cloud.folders",
             "notebook.open", "notebook.close", "page.attach", "page.transcript", "task.create"}
PLACEHOLDER = re.compile(r"\{\{\s*[^{}]+?\s*\}\}")


class ToolError(RuntimeError):
    pass


def cli():
    """Path of notecraft-cli, or exit with a hint."""
    path = shutil.which("notecraft-cli") or os.path.expanduser("~/.local/bin/notecraft-cli")
    if not os.path.isfile(path):
        sys.exit("notecraft-cli not found (expected on PATH or in ~/.local/bin)")
    return path


def add_notebooks_arg(ap):
    ap.add_argument("--notebooks", default=os.environ.get("NOTECRAFT_NOTEBOOKS"),
                    help="the notebooks folder (default: $NOTECRAFT_NOTEBOOKS; required)")


def notebooks_dir(value, writes=False, allow_real=False):
    """Resolve the notebooks folder; refuse a missing one, and the person's own when writing
    unless allow_real (the caller then made a backup first)."""
    if not value:
        sys.exit("name the notebooks folder: --notebooks DIR or NOTECRAFT_NOTEBOOKS "
                 "(the CLI would otherwise use ~/Documents/NoteCraft, the person's own notes)")
    path = os.path.realpath(os.path.expanduser(value))
    if not os.path.isdir(path):
        sys.exit("notebooks folder does not exist: %s" % path)
    if writes and path == REAL_FOLDER and not allow_real:
        sys.exit("%s is the person's own notebooks folder: back it up first "
                 "(nc_session.py --backup) and pass --real to write there" % path)
    return path


def run_cli(args, notebooks, check=True):
    """Run notecraft-cli with --notebooks; return CompletedProcess."""
    proc = subprocess.run([cli()] + args + ["--notebooks", notebooks], capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise ToolError("notecraft-cli %s failed: %s" % (" ".join(args[:2]), (proc.stderr or proc.stdout).strip()))
    return proc


def rel(path, notebooks):
    """A path the commands take: relative to the notebooks folder, slashes."""
    real = os.path.realpath(path.strip())
    if real.startswith(notebooks + os.sep):
        return real[len(notebooks) + 1:]
    return path.strip()


def parse_tree(text):
    """[{depth, title, kind, format, path}] from tree output."""
    out = []
    for line in text.splitlines():
        m = TREE_LINE.match(line)
        if m:
            out.append({"depth": len(m.group(1)) // 2, "title": m.group(2), "kind": m.group(3),
                        "format": m.group(4), "path": m.group(5)})
    return out


def split_load(text):
    """page.load output -> (format, title, body).

    The CLI prints `cmgfm page "T" (N characters)` then the body; an MCP session returns
    JSON {"body", "format", "title"}."""
    if text.lstrip().startswith("{"):
        try:
            d = json.loads(text)
            return d.get("format"), d.get("title"), d.get("body", "")
        except ValueError:
            pass
    head, _, body = text.partition("\n")
    m = re.match(r'^(html|cmgfm) page "(.*)" \(\d+ characters\)$', head)
    if not m:
        return None, None, text
    return m.group(1), m.group(2), body


def check_problems(text):
    """notebook.check output -> list of problems (CLI text or MCP JSON)."""
    t = text.strip()
    if t.startswith("{"):
        return json.loads(t).get("problems", [])
    return [] if re.search(r", 0 problems$", t) else [t]


def parse_commands(text):
    """`notecraft-cli commands` -> [{id, label, params: [lines]}]."""
    cmds, cur = [], None
    for line in text.splitlines():
        if line and not line.startswith(" "):
            cur = {"id": line.strip(), "label": "", "params": []}
            cmds.append(cur)
        elif cur is not None and line.strip():
            if not cur["label"]:
                cur["label"] = line.strip()
            else:
                cur["params"].append(line.strip())
    return cmds


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Session:
    """A notecraft-cli MCP session over one notebooks folder."""

    def __init__(self, notebooks):
        self.notebooks = notebooks
        self._id = 0
        self._stderr = tempfile.TemporaryFile(mode="w+")
        self.proc = subprocess.Popen([cli(), "mcp", "--notebooks", notebooks], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=self._stderr, text=True, bufsize=1)
        self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "notecraft-skill", "version": "1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _send(self, msg):
        try:
            self.proc.stdin.write(json.dumps(msg) + "\n")
            self.proc.stdin.flush()
        except BrokenPipeError:
            raise ToolError(self._exit_reason()) from None

    def _exit_reason(self):
        self.proc.wait(timeout=5)
        self._stderr.seek(0)
        return self._stderr.read().strip() or "notecraft-cli mcp exited unexpectedly"

    def _rpc(self, method, params):
        self._id += 1
        self._send({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params})
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise ToolError(self._exit_reason())
            msg = json.loads(line)
            if msg.get("id") == self._id:
                if "error" in msg:
                    raise ToolError(json.dumps(msg["error"]))
                return msg["result"]

    def tool(self, name, args=None):
        """Call an MCP tool; return its text; raise ToolError on isError."""
        res = self._rpc("tools/call", {"name": name, "arguments": args or {}})
        text = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        if res.get("isError"):
            raise ToolError("%s: %s" % (name, text))
        return text

    def run(self, command, **params):
        """Run one engine command by id, in the session or, for HOST_PATH ones, by `notecraft-cli run`.

        `run` answers in text where the session answers in JSON (backup.*)."""
        if command == "export.write":
            raise ToolError("export.write: refused in a session since 0.0.43; use nc_session.py --export")
        if command in HOST_PATH or (command == "notebook.create" and params.get("folder")):
            args = ["%s=%s" % (k, str(v).lower() if isinstance(v, bool) else v) for k, v in params.items()]
            out = run_cli(["run", command] + args, self.notebooks).stdout.rstrip("\n")
            self.tool("execute", {"command": "tree.refresh", "params": {}})  # see what the other process did
            return out
        try:
            return self.tool("execute", {"command": command, "params": params})
        except ToolError as e:
            raise ToolError(str(e).replace("execute: ", command + ": ", 1)) from None

    def load(self, path):
        return split_load(self.run("page.load", path=path))

    def tree(self, path=None):
        return parse_tree(self.run("tree.read", **({"path": path} if path else {})))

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
