#!/usr/bin/env python3
"""rpr.py: build, inspect, edit, render and script REAPER projects from the command line.

Every command except `live` runs the real REAPER in a hidden, throw-away instance with its own
settings folder. The user's REAPER, its settings and the input files are never touched.
"""
import argparse
import array
import base64
import difflib
import glob
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.environ.get("REAPER_APP", "/Applications/REAPER.app")
USER = os.path.expanduser("~/Library/Application Support/REAPER")
TAG = "rpr-job-"


class Fail(Exception):
    pass


def sh(*a, **k):
    return subprocess.run(a, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **k)


# -- running REAPER ---------------------------------------------------------------------------
def lua(v):
    if v is None:
        return "nil"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return '"' + "".join(c if c.isalnum() or c in " _-./:#$" else "".join("\\%03d" % b for b in c.encode()) for c in v) + '"'
    if isinstance(v, (list, tuple)):
        return "{" + ",".join(lua(x) for x in v) + "}"
    return "{" + ",".join("[%s]=%s" % (lua(str(k)), lua(x)) for k, x in v.items()) + "}"


def profile(d):
    cfg = d + "/cfg"
    os.mkdir(cfg)
    os.mkdir(d + "/peaks")
    keep = []
    if os.path.isdir(USER):
        def clone(src, dst):
            if sh("cp", "-cR", src, dst).returncode:
                sh("cp", "-R", src, dst)
        for n in ("Effects", "presets", "FXChains"):
            if os.path.isdir(USER + "/" + n):
                clone(USER + "/" + n, cfg + "/" + n)
        os.mkdir(cfg + "/Data")
        for p in glob.glob(USER + "/Data/*"):
            if not p.endswith("_icons"):
                clone(p, cfg + "/Data/")
        for p in glob.glob(USER + "/*.ini") + glob.glob(USER + "/*-install-rev.txt"):
            if os.path.basename(p) not in ("reaper.ini", "reaper-wndpos.ini"):
                shutil.copy(p, cfg)
        try:  # the user's plug-in folders
            keep = [x.strip() for x in open(USER + "/reaper.ini", errors="replace") if re.match(r"(vst|clap|lv2|au)\w*path\w*=", x)]
        except OSError:
            pass
    # coreaudiobs: without it REAPER asks for an audio device and waits
    with open(cfg + "/reaper.ini", "w") as f:
        f.write("[reaper]\ncoreaudiobs=512\ncoreaudioindevnew=<none>\ncoreaudiooutdevnew=<none>\n"
                "verchk=0\nrenderclosewhendone=4\naltpeaks=5\naltpeakspath=%s/peaks\n%s\n" % (d, "\n".join(keep)))
    return cfg + "/reaper.ini"


def dialogs(pid):
    s = sh("osascript", "-e", 'tell application "System Events" to get value of every static text of every window '
           'of (first process whose unix id is %s)' % pid).stdout.decode()
    s = re.sub(r"(, )?missing value", "", s).strip(" ,\n")
    return s[:600]


def script(d, body, args):
    res = d + "/result.json"
    with open(HERE + "/rpr_engine.lua") as f:
        engine = f.read()
    src = """ARGS=%s
local RESULT=%s
%s
local function finish(ok, v)
  local o = {ok = ok, value = v, warnings = R.warnings, log = R.log}
  local f = io.open(RESULT .. ".part", "w")
  f:write(R.json(o)) f:close()
  os.rename(RESULT .. ".part", RESULT)
end
R.finish = finish
local function job()
%s
end
local ok, v = xpcall(job, function(e) return tostring(e) .. (tostring(e):find("job%%.lua:%%d+:") and "\\n" .. debug.traceback("", 2) or "") end)
if not (ok and v == "WAIT") then finish(ok, v) end
""" % (lua(args), lua(res), engine, body)
    p = d + "/job.lua"
    with open(p, "w") as f:
        f.write(src)
    return p, res


def outcome(res, quiet=False):
    with open(res, errors="replace") as f:
        o = json.load(f)
    if not quiet:
        for w in o["warnings"]:
            print("WARN  " + w, file=sys.stderr)
    if not o["ok"]:
        v = re.sub(r"\.\.\.[^\s:]*/", "", str(o["value"])).splitlines()
        own = [x for x in v if "job.lua" not in x and "[C]:" not in x and x.strip() not in ("", "stack traceback:")]
        raise Fail("\n".join(own or v))
    return o["value"]


LIMIT = [60]


def run(body, args=None, timeout=None, setup=None):
    """Run Lua in a fresh hidden REAPER and return what it returns."""
    if not os.path.isdir(APP):
        raise Fail("REAPER not found at %s (set REAPER_APP)" % APP)
    timeout = timeout or LIMIT[0]
    d = os.path.realpath(tempfile.mkdtemp(prefix=TAG))
    proc = None
    try:
        ini = profile(d)
        if setup:
            setup(d)
        p, res = script(d, body, args or {})
        # Started directly, not with `open`: this way REAPER may read what the terminal may read. With `open`
        # macOS asks for access to Documents, external disks and so on, and the hidden job waits forever.
        # ApplePersistenceIgnoreState: no question about reopening windows after a crash.
        proc = subprocess.Popen([APP + "/Contents/MacOS/REAPER", "-cfgfile", ini, "-newinst", "-nosplash", "-ignoreerrors", "-new", p,
                                 "-ApplePersistenceIgnoreState", "YES"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t0, hidden = time.time(), False
        while not os.path.exists(res):
            time.sleep(0.05)
            if proc.poll() is not None and not os.path.exists(res):
                raise Fail("REAPER quit in the middle of the job (a plug-in crash?)")
            if not hidden and time.time() - t0 > 0.8:  # a longer job: keep its window out of the way
                hidden = True
                subprocess.Popen(["osascript", "-e", 'tell application "System Events" to set visible of (first process whose unix id is %d) to false'
                                  % proc.pid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if time.time() - t0 > timeout:
                raise Fail("REAPER did not finish in %d s; open window says: %s" % (timeout, dialogs(proc.pid) or "nothing"))
        return outcome(res)
    finally:
        if proc and proc.poll() is None:
            proc.kill()  # only the instance started above
            proc.wait()
        shutil.rmtree(d, ignore_errors=True)


OPEN = """
local function open(p)
  reaper.Main_openProject("noprompt:" .. p)
  local _, now = reaper.EnumProjects(-1)
  if now ~= p then error("REAPER could not open " .. p, 0) end
end
local function save(p)
  reaper.Main_SaveProjectEx(0, p, 0)
  if not reaper.file_exists(p) then error("could not save " .. p, 0) end
end
"""


# -- printing ---------------------------------------------------------------------------------
def clock(s):
    m, x = divmod(round(s, 2), 60)
    return "%d:%05.2f" % (m, x)


def dbs(x):
    return "-inf" if x is None or x <= -149 else "%+.1f" % (x + 0.0 if abs(x) > 0.04 else 0)


NAMES = "C C# D D# E F F# G G# A A# B".split()


def note(p):
    return NAMES[p % 12] + str(p // 12 - 1)


def flags(t):
    f = [k for k in ("mute", "solo") if t[k]]
    if not t["main_send"]:
        f.append("no master send")
    if t["channels"] != 2:
        f.append("%d channels" % t["channels"])
    return f


def show(s, notes=False, fx=False, only=None):
    print("%s  %s  %g bpm  %s%s" % (s["title"] or "(untitled)", clock(s["length"]), s["bpm"], s["time_signature"],
                                     "  %d Hz" % s["sample_rate"] if s.get("sample_rate") else ""))
    for t in s["tempo"][1:]:
        print("  tempo %s: %g bpm" % (clock(t["at"]), t["bpm"]))
    missing = []
    for i, t in enumerate(s["tracks"] + [s["master"]], 1):
        if only and t["name"].lower() not in only:
            continue
        pad = "  " * t["depth"]
        print("%s%s %s  %s dB  pan %+.2f%s" % (pad, "%2d" % i if t is not s["master"] else " M", t["name"] or "(no name)",
                                                dbs(t["volume_db"]), t["pan"], "  [%s]" % ", ".join(flags(t)) if flags(t) else ""))
        pad += "     "
        for f in t["fx"]:
            st = "" if f["enabled"] else "  BYPASSED"
            st += "  OFFLINE" if f["offline"] else ""
            print("%sfx %s%s%s" % (pad, f["name"] + (" (%s)" % f["type"] if f.get("type") else ""), "  preset " + f["preset"] if f.get("preset") else "", st))
            if fx:
                print("%s   %s" % (pad, "; ".join("%s=%s" % kv for kv in f["params"].items() if kv[0] not in ("Bypass", "Delta"))))
        for x in t["sends"]:
            print("%ssend -> %s  %s dB%s%s" % (pad, x["to"], dbs(x["db"]), "  pre-fader" if x["pre"] else "",
                                              ("  to channels %d/%d" % (x["channel"] + 1, x["channel"] + 2) if x["channel"] else "") + ("  with MIDI" if x["midi"] else "")))
        for e in t["envelopes"]:
            if len(e["points"]) > 1:
                print("%senvelope %s: %d points" % (pad, e["name"], len(e["points"])))
        for k, it in enumerate(t["items"]):
            if k == 40 and not notes:
                print("%s... %d more items" % (pad, len(t["items"]) - 40))
                break
            extra = []
            if it.get("midi"):
                extra.append("%d notes" % len(it["notes"]))
            elif it.get("file"):
                extra.append(os.path.basename(it["file"]))
                if it["offset"]:
                    extra.append("from %s" % clock(it["offset"]))
            if it["gain_db"] and abs(it["gain_db"]) > 0.04:
                extra.append(dbs(it["gain_db"]) + " dB")
            if abs(it.get("take_gain_db") or 0) > 0.04:
                extra.append("take %s dB" % dbs(it["take_gain_db"]))
            if it.get("rate", 1) != 1:
                extra.append("rate %g" % it["rate"])
            if it["mute"]:
                extra.append("muted")
            if it.get("missing"):
                extra.append("MISSING FILE")
                missing.append(it["file"])
            print("%sitem %s - %s  %s  (%s)" % (pad, clock(it["at"]), clock(it["at"] + it["length"]), it.get("name") or "", ", ".join(extra)))
            if notes and it.get("midi"):
                print("%s   %s" % (pad, " ".join("%s@%g+%g" % (note(n[0]), round(n[1], 3), round(n[2], 3)) for n in it["notes"])))
    for m in s["markers"]:
        print("marker %s  %s" % (clock(m["at"]), m["name"]))
    for m in s["regions"]:
        print("region %s - %s  %s" % (clock(m["from"]), clock(m["to"]), m["name"]))
    for p in sorted(set(missing)):
        print("WARN  missing file: " + p)


def flat(v, pre=""):
    out = {}
    if isinstance(v, dict):
        for k, x in v.items():
            if k not in ("name", "depth") or not isinstance(x, (str, int)):
                out.update(flat(x, pre + "." + k if pre else k))
            else:
                out[pre + "." + k if pre else k] = x
    elif isinstance(v, list) and v and isinstance(v[0], dict):
        for i, x in enumerate(v, 1):
            out.update(flat(x, "%s[%d]" % (pre, i)))
    elif isinstance(v, float):
        out[pre] = round(v, 3)
    elif isinstance(v, list):
        out[pre] = [[round(y, 3) if isinstance(y, float) else y for y in x] if isinstance(x, list) else x for x in v]
    else:
        out[pre] = v
    return out


def brief(v):
    s = json.dumps(v, ensure_ascii=False)
    if isinstance(v, str) and len(s) >= 110:
        return '"...' + v[-90:] + '"'  # a path: its end tells more
    return s if len(s) < 110 else s[:100] + "... (%d)" % (len(v) if hasattr(v, "__len__") else 0)


def compare(a, b, limit=80):
    """Changes between two states; tracks are matched by REAPER's track id, else by name."""
    out = []

    def keyed(s):
        d = {}
        for t in s["tracks"] + [s["master"]]:
            k, n = t["name"], 2
            while k in d:
                k, n = "%s (%d)" % (t["name"], n), n + 1
            d[k] = t
        return d
    ta, tb = keyed(a), keyed(b)
    ids = {t["guid"]: k for k, t in ta.items()}
    for k in list(tb):
        old = ids.get(tb[k]["guid"])
        if old and old != k and old not in tb and k not in ta:
            out.append("~ track %s renamed %s" % (old, k))
            tb[old] = tb.pop(k)
    for kind in ("markers", "regions"):
        def line(m):
            return "%s %s%s  %s" % (kind[:-1], clock(m.get("at", m.get("from"))), " - " + clock(m["to"]) if "to" in m else "", m["name"])
        la, lb = [line(m) for m in a[kind]], [line(m) for m in b[kind]]
        for x in lb:  # one by one, so that a second copy of a region counts
            if x in la:
                la.remove(x)
            else:
                out.append("+ " + x)
        out += ["- " + x for x in la]
    for k in ta:
        if k not in tb:
            out.append("- track %s" % k)
    for k in tb:
        if k not in ta:
            out.append("+ track %s (%d items, %d fx)" % (k, len(tb[k]["items"]), len(tb[k]["fx"])))
            continue
        x, y = ta[k], tb[k]
        sx, sy = [["%s %s dB%s channel %d%s" % (q["to"], dbs(q["db"]), " pre-fader" if q["pre"] else "", q["channel"] + 1,
                                                 (" +MIDI" if q["midi"] else "") + (" muted" if q["mute"] else ""))
                   for q in z["sends"]] for z in (x, y)]
        out += ["- %s send -> %s" % (k, q) for q in sx if q not in sy] + ["+ %s send -> %s" % (k, q) for q in sy if q not in sx]
        for part in ("items", "envelopes"):
            if len(x[part]) != len(y[part]):
                out.append("~ %s: %d -> %d %s" % (k, len(x[part]), len(y[part]), part))
            if part == "items":  # align, so that one new item is not reported as a change of all
                def key(i):
                    return json.dumps({n: round(v, 3) if isinstance(v, float) else v for n, v in i.items()}, sort_keys=True)
                def drop(i):
                    return {n: v for n, v in i.items() if n != "guid"}
                ga, gb = {i["guid"]: i for i in x[part]}, {i["guid"]: i for i in y[part]}
                for i in x[part]:  # the same item in both: say what happened to it
                    if i["guid"] in gb:
                        fo, fw = flat(drop(i)), flat(drop(gb[i["guid"]]))
                        for q in sorted(set(fo) | set(fw)):
                            if fo.get(q) != fw.get(q):
                                out.append("~ %s item %s at %s: %s" % (k, i.get("name") or "", clock(i["at"]), "moved to " + clock(fw["at"]) if q == "at"
                                                                       else "%s %s -> %s" % (q, brief(fo.get(q)), brief(fw.get(q)))))
                x = dict(x, items=[drop(i) for i in x[part] if i["guid"] not in gb])
                y = dict(y, items=[drop(i) for i in y[part] if i["guid"] not in ga])
                sm = difflib.SequenceMatcher(None, [key(i) for i in x[part]], [key(i) for i in y[part]], False)
                for op, i1, i2, j1, j2 in sm.get_opcodes():
                    if op == "equal":
                        continue
                    for n in range(max(i2 - i1, j2 - j1)):
                        o = x[part][i1 + n] if i1 + n < i2 else None
                        w = y[part][j1 + n] if j1 + n < j2 else None
                        if o and w:
                            fo, fw = flat(o), flat(w)
                            out += ["~ %s item at %s: %s %s -> %s" % (k, clock(o["at"]), q, brief(fo.get(q)), brief(fw.get(q)))
                                    for q in sorted(set(fo) | set(fw)) if fo.get(q) != fw.get(q)]
                        else:
                            i = o or w
                            out.append("%s %s item %s - %s %s" % ("-" if o else "+", k, clock(i["at"]), clock(i["at"] + i["length"]), i.get("name") or ""))
        fx = []
        for z in (x, y):
            d = {}
            for f in z["fx"]:
                k2, n = f["name"], 2
                while k2 in d:
                    k2, n = "%s (%d)" % (f["name"], n), n + 1
                d[k2] = f
            fx.append(d)
        out += ["- %s fx %s" % (k, f) for f in fx[0] if f not in fx[1]] + ["+ %s fx %s, position %d of %d" % (k, f, n, len(fx[1]))
                                                                                  for n, f in enumerate(fx[1], 1) if f not in fx[0]]
        for f in fx[0]:
            if f in fx[1]:
                fa, fb = flat(fx[0][f]), flat(fx[1][f])
                out += ["~ %s fx %s: %s %s -> %s" % (k, f, q.replace("params.", ""), brief(fa.get(q)), brief(fb.get(q)))
                        for q in sorted(set(fa) | set(fb)) if fa.get(q) != fb.get(q)]
        both = [f for f in fx[0] if f in fx[1]]
        if both != [f for f in fx[1] if f in fx[0]]:
            out.append("~ %s: fx order changed" % k)
        skip = ("items", "guid", "fx", "name", "sends")
        fa, fb = flat({n: v for n, v in x.items() if n not in skip}), flat({n: v for n, v in y.items() if n not in skip})
        out += ["~ %s: %s %s -> %s" % (k, q, brief(fa.get(q)), brief(fb.get(q))) for q in sorted(set(fa) | set(fb)) if fa.get(q) != fb.get(q)]
    top = ("tracks", "master", "markers", "regions")
    fa, fb = flat({k: v for k, v in a.items() if k not in top}), flat({k: v for k, v in b.items() if k not in top})
    out += ["~ project: %s %s -> %s" % (q, brief(fa.get(q)), brief(fb.get(q))) for q in sorted(set(fa) | set(fb)) if fa.get(q) != fb.get(q)]
    order = [k for k in ta if k in tb], [k for k in tb if k in ta]
    place = {id(t): n for n, t in enumerate(b["tracks"])}
    if order[0] != sorted(order[0], key=lambda k: place.get(id(tb[k]), 1e9)):
        out.append("~ track order: " + ", ".join(t["name"] for t in b["tracks"]))
    return out if len(out) <= limit else out[:limit] + ["... %d more changes" % (len(out) - limit)]


# -- files ------------------------------------------------------------------------------------
def source(p):
    p = os.path.abspath(os.path.expanduser(p))
    if not os.path.isfile(p):
        raise Fail("no such file: " + p)
    return os.path.realpath(p)


def target(p, force, src=None):
    p = os.path.realpath(os.path.expanduser(p))
    if src and os.path.exists(p) and os.path.samefile(p, src):
        raise Fail("output is the input file; choose another name")
    if os.path.exists(p) and not force:
        raise Fail("%s exists (use --force to replace it)" % p)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


class Tidy:
    """REAPER leaves an empty Media folder and a Backups folder next to a project it saves: remove the ones we caused."""
    def __init__(self, out):
        self.new = [d for d in (os.path.dirname(out) + "/Media", os.path.dirname(out) + "/Backups") if not os.path.exists(d)]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for d in self.new:
            if d.endswith("Backups"):
                shutil.rmtree(d, ignore_errors=True)
            elif os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)


def moved_note(src, out):
    if os.path.dirname(src) != os.path.dirname(out):
        print("note: saved in another folder, so media outside it is now referenced by absolute path")


def relative(p):
    """Media next to the project: relative paths, as REAPER itself writes them, so the folder can be moved."""
    with open(p, encoding="utf-8", errors="surrogateescape", newline="") as f:
        t = f.read()
    here = re.escape(os.path.dirname(p) + "/")
    with open(p, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(re.sub(r'(?m)^(\s*FILE ["\'`]?)' + here, r"\1", t))


def load_spec(path):
    with open(path, encoding="utf-8") as f:
        try:
            s = json.load(f)
        except ValueError as e:
            raise Fail("%s is not valid JSON: %s" % (path, e))
    base, first = os.path.dirname(os.path.abspath(path)), []

    def fix(o, k):
        p = os.path.normpath(os.path.join(base, os.path.expanduser(o[k])))
        if not os.path.isfile(p):
            raise Fail("no such file in the spec: " + p)
        o[k] = p
        first.append(p)

    known = {"name", "rename", "remove", "color", "volume_db", "pan", "mute", "solo", "phase", "channels", "main_send", "fx",
             "items", "clear_items", "gm", "sends", "duck", "envelopes", "tracks"}

    def walk(ts):
        for t in ts:
            if "name" not in t:
                raise Fail("a track has no name: %s" % json.dumps(t)[:100])
            if set(t) - known:
                raise Fail("track %s: unknown key %s (known: %s)" % (t["name"], ", ".join(set(t) - known), ", ".join(sorted(known))))
            for it in t.get("items", []):
                if "file" in it:
                    fix(it, "file")
            for f in t.get("fx", []):
                if isinstance(f, dict) and "sample" in f:
                    fix(f, "sample")
            walk(t.get("tracks", []))
    walk(s.get("tracks", []))
    top = {"title", "author", "bpm", "time_signature", "sample_rate", "tempo", "tracks", "master", "markers", "regions"}
    if set(s) - top:
        raise Fail("unknown key %s (known: %s)" % (", ".join(set(s) - top), ", ".join(sorted(top))))
    return s, first


def probe_rate(files):
    for p in files:
        r = sh("ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate", "-of", "csv=p=0", p).stdout.decode().strip()
        if r.isdigit():
            return int(r)


# -- commands ---------------------------------------------------------------------------------
def cmd_info(a):
    for p in a.project:
        s = run(OPEN + "open(ARGS.p) return R.state()", {"p": source(p)})
        if len(a.project) > 1:
            print("== " + p)
        if a.json:
            print(json.dumps(s, indent=1, ensure_ascii=False))
        else:
            show(s, a.notes, a.fx, [x.lower() for x in a.track] if a.track else None)


def cmd_build(a):
    spec, files = load_spec(a.spec)
    out = target(a.output, a.force)
    spec.setdefault("sample_rate", probe_rate(files) or 48000)
    with Tidy(out):
        s = run(OPEN + "R.apply(ARGS.spec) save(ARGS.out) open(ARGS.out) return R.state()", {"spec": spec, "out": out})
    relative(out)
    print("wrote " + out)
    show(s)


def cmd_edit(a):
    src = source(a.project)
    out = target(a.output, a.force, src)
    if not a.spec and not a.lua:
        raise Fail("nothing to do: give --spec and/or --lua")
    spec = load_spec(a.spec)[0] if a.spec else None
    code = None
    if a.lua:
        code = open(a.lua, encoding="utf-8").read() if os.path.isfile(a.lua) else a.lua
    tidy = Tidy(out)
    s = run(OPEN + """
open(ARGS.p)
local before = R.state()
if ARGS.spec then R.apply(ARGS.spec) end
if ARGS.code then
  print = function(...) local t = table.pack(...) for i = 1, t.n do t[i] = tostring(t[i]) end R.log[#R.log + 1] = table.concat(t, "  ") end
  reaper.ShowConsoleMsg = function(x) R.log[#R.log + 1] = (x:gsub("\\n$", "")) end
  local f, e = load(ARGS.code, "=edit.lua")
  if not f then error(e, 0) end
  f()
end
save(ARGS.out) open(ARGS.out)
return {before = before, after = R.state(), log = R.log}""", {"p": src, "out": out, "spec": spec, "code": code}, a.timeout)
    for x in s["log"]:
        print("| " + x)
    tidy.__exit__()
    relative(out)
    print("wrote " + out)
    moved_note(src, out)
    print("\n".join(compare(s["before"], s["after"])) or "no change")


def cmd_diff(a):
    s = run(OPEN + "open(ARGS.a) local x = R.state() open(ARGS.b) return {x, R.state()}", {"a": source(a.a), "b": source(a.b)})
    print("\n".join(compare(*s, limit=400)) or "no difference")


def cmd_tighten(a):
    src = source(a.project)
    out = target(a.output, a.force, src)
    names = [x.strip() for x in a.tracks.split(",")] if a.tracks else None
    tidy = Tidy(out)
    s = run(OPEN + """
open(ARGS.p)
local r, listen, keep = reaper, {}, {}
for _, n in ipairs(ARGS.keep or {}) do keep[R.track(n)] = true end
if ARGS.tracks then for _, n in ipairs(ARGS.tracks) do listen[#listen + 1] = R.track(n) end
else for _, t in ipairs(R.tracks()) do if not keep[t] and r.CountTrackMediaItems(t) > 0 then listen[#listen + 1] = t end end end
local function ending() -- end of the last item outside the kept tracks
  local e = 0
  for _, it in ipairs(R.items()) do
    if not keep[r.GetMediaItem_Track(it)] then e = math.max(e, r.GetMediaItemInfo_Value(it, "D_POSITION") + r.GetMediaItemInfo_Value(it, "D_LENGTH")) end
  end
  return e
end
local end0 = ending()
local before, gaps, chunks, total, n = R.state(), R.silences(listen, ARGS.db, ARGS.over), {}, 0, 0
for t in pairs(keep) do chunks[#chunks + 1] = {r.GetTrackGUID(t), select(2, r.GetTrackStateChunk(t, "", false))} end
local list = {}
for i = #gaps, 1, -1 do
  local s, e = gaps[i][1], gaps[i][2]
  local edge = s < 0.001 or e > before.length - 0.05
  if not edge or ARGS.edges then
    local k = ARGS.to / 2
    local from, to = s + k, e - k
    if s < 0.001 then from, to = 0, e - ARGS.to elseif edge then from, to = s + ARGS.to, e end
    if to - from > 0.01 then R.cut(from, to) total = total + to - from n = n + 1 table.insert(list, 1, {s, e}) end
  end
end
for _, c in ipairs(chunks) do
  for _, t in ipairs(R.tracks()) do if r.GetTrackGUID(t) == c[1] then r.SetTrackStateChunk(t, c[2], false) end end
end
local moved = end0 - ending() -- a music bed that ran to the end still ends the same distance after the last voice
for t in pairs(keep) do
  for _, it in ipairs(R.items(t)) do
    local p, l = r.GetMediaItemInfo_Value(it, "D_POSITION"), r.GetMediaItemInfo_Value(it, "D_LENGTH")
    if p + l > end0 - 0.05 and l - moved > 0.1 then r.SetMediaItemInfo_Value(it, "D_LENGTH", l - moved) end
  end
end
save(ARGS.out) open(ARGS.out)
return {before = before, after = R.state(), total = total, n = n, list = list}""",
            {"p": src, "out": out, "tracks": names, "keep": [x.strip() for x in a.keep.split(",")] if a.keep else None,
             "db": a.threshold, "over": a.over, "to": a.to, "edges": a.edges}, a.timeout)
    tidy.__exit__()
    relative(out)
    print("wrote " + out)
    moved_note(src, out)
    for x in s["list"]:
        print("  pause %s - %s (%.2f s)" % (clock(x[0]), clock(x[1]), x[1] - x[0]))
    print("%d pauses shortened to %.2f s, %.2f s removed: %s -> %s" % (s["n"], a.to, s["total"], clock(s["before"]["length"]), clock(s["after"]["length"])))
    if a.keep:
        print("not cut, only its end moved: " + a.keep)
        for t in s["after"]["tracks"]:
            if t["name"] in a.keep.split(",") and any(len(e["points"]) > 1 for e in t["envelopes"]):
                print("WARN  %s has envelopes drawn for the old timing; redo them" % t["name"])
    for m in s["after"]["markers"]:
        print("marker %s  %s" % (clock(m["at"]), m["name"]))


def fmt(name):
    """wav16/24/32f, aiff16/24, flac16/24, mp3 or mp3-192, ogg, opus -> (RENDER_FORMAT, extension)"""
    m = re.match(r"^(wav|aiff?|flac|mp3|ogg|opus)-?(\d+)?f?k?$", name.lower())
    if not m:
        raise Fail("format %s: use wav16, wav24, wav32, aiff24, flac16, flac24, mp3-320, mp3-192, ogg, opus" % name)
    k, n = m.group(1), int(m.group(2) or 0)
    if k == "wav":
        return base64.b64encode(b"evaw" + bytes([n or 24, 0, 1])).decode(), "wav"
    if k.startswith("aif"):
        return base64.b64encode(b"ffia" + bytes([n or 24, 0, 0])).decode(), "aif"
    if k == "flac":
        return base64.b64encode(b"calf" + struct.pack("<II", n or 24, 8)).decode(), "flac"
    if k == "mp3":
        n = n or 320
        return base64.b64encode(b"l3pm" + struct.pack("<IIIIIII", n, 1, 5, 0xffffffff, 4, n, 0)).decode(), "mp3"
    return ("dmdnb2ZmZj8AgAAAAIAAAAAgAAAAAAEAAA==", "ogg") if k == "ogg" else ("U2dnTwAAAEMACgAAAAAAAAAA", "opus")


def measure(p):
    e = sh("ffmpeg", "-hide_banner", "-nostats", "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-").stderr.decode()
    i, pk = re.findall(r"I:\s+(\S+) LUFS", e), re.findall(r"Peak:\s+(\S+) dBFS", e)
    d = sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p).stdout.decode().strip()
    return float(d or 0), float(i[-1]) if i else None, float(pk[-1].replace("-inf", "-150")) if pk else None


def is_mono(p):
    """Left and right are the same: worth knowing for a pad that should be wide."""
    e = sh("ffmpeg", "-hide_banner", "-nostats", "-i", p, "-af", "pan=mono|c0=c0-c1,volumedetect", "-f", "null", "-").stderr.decode()
    m = re.search(r"max_volume: (\S+) dB", e)
    return bool(m) and float(m.group(1)) < -70


def clean(n):
    return re.sub(r'[/\\:*?"<>|\x00-\x1f]+', "-", n).strip(" .") or "untitled"


def cmd_render(a):
    files = []
    for p in a.project:
        p = os.path.expanduser(p)
        found = sorted(glob.glob(glob.escape(p) + "/*.[rR][pP][pP]")) if os.path.isdir(p) else [p]
        if not found:
            raise Fail("no .rpp in " + p)
        files += [source(x) for x in found]
    fs = [fmt(x) for x in a.format.split(",")]
    outdir = os.path.realpath(os.path.expanduser(a.output))
    bad = 0
    for p in files:
        try:
            bad += render_one(a, p, fs, outdir)
        except Fail as e:
            print("FAIL  %s: %s" % (os.path.basename(p), e))
            bad += 1
    return 1 if bad else 0


def render_one(a, p, fs, outdir):
    stem, tmp = clean(a.name or os.path.splitext(os.path.basename(p))[0]), {}
    norm = {}
    if a.lufs is not None:
        norm = {"flag": 1, "to": a.lufs, "ceil": a.ceiling}
    elif a.peak is not None:
        norm = {"flag": 1 | 4, "to": a.peak}
    args = {"p": p, "fs": [f for f, _ in fs], "stems": a.stems, "regions": a.regions, "mix": a.mix or not (a.stems or a.regions),
            "range": a.range.split("-", 1) if a.range else None, "norm": norm, "tail": a.tail, "rate": a.rate, "ch": 1 if a.mono else 2}
    tmp["d"] = os.path.realpath(tempfile.mkdtemp(prefix="rpr-out-"))
    args["d"] = tmp["d"]
    tidy = Tidy(p)
    try:
        s = run(OPEN + """
open(ARGS.p)
local r, jobs, out = reaper, {}, {}
local function S(k, v) r.GetSetProjectInfo_String(0, k, v, true) end
local function N(k, v) r.GetSetProjectInfo(0, k, v, true) end
local st = R.state()
if st.length <= 0 then error("the project is empty", 0) end
local a, b = 0, st.length + (ARGS.tail or 0)
if ARGS.range then a, b = R.time(ARGS.range[1]), R.time(ARGS.range[2]) end
if ARGS.mix then jobs[1] = {name = "", a = a, b = b} end
if ARGS.regions then
  if #st.regions == 0 then error("the project has no regions", 0) end
  for _, x in ipairs(st.regions) do jobs[#jobs + 1] = {name = x.name, a = x.from, b = x.to, kind = "region"} end
end
if ARGS.stems then
  for i, t in ipairs(st.tracks) do
    local take
    if ARGS.stems == "top" then take = t.depth == 0 elseif ARGS.stems == "all" then take = #t.items > 0 or #t.fx > 0
    else for n in ARGS.stems:gmatch("[^,]+") do if R.track(n:match("^%s*(.-)%s*$")) == r.GetTrack(0, i - 1) then take = true end end end
    if take and not t.mute then jobs[#jobs + 1] = {name = t.name ~= "" and t.name or "track " .. i, a = a, b = b, track = i, kind = "stem"} end
  end
end
S("RENDER_FILE", ARGS.d) N("RENDER_BOUNDSFLAG", 0) N("RENDER_TAILFLAG", 0) N("RENDER_ADDTOPROJ", 0)
N("RENDER_CHANNELS", ARGS.ch) N("RENDER_SRATE", ARGS.rate or 0) N("RENDER_DITHER", 0)
local n = ARGS.norm
N("RENDER_NORMALIZE", n.flag and n.flag + (n.ceil and 64 + 128 or 0) or 0)
if n.flag then N("RENDER_NORMALIZE_TARGET", R.lin(n.to)) end
if n.ceil then N("RENDER_BRICKWALL", R.lin(n.ceil)) end
for i, j in ipairs(jobs) do
  N("RENDER_STARTPOS", j.a) N("RENDER_ENDPOS", j.b)
  for k, t in ipairs(R.tracks()) do r.SetTrackSelected(t, k == j.track) end
  local tr = j.track and r.GetTrack(0, j.track - 1)
  local midi = tr and r.GetMediaTrackInfo_Value(tr, "B_MAINSEND") == 0 and r.GetTrackNumSends(tr, 0) > 0 and r.TrackFX_GetInstrument(tr) < 0
  if midi then r.SetMediaTrackInfo_Value(tr, "I_SOLO", 2) end -- plays through another track: solo it instead
  N("RENDER_SETTINGS", tr and not midi and 3 or 0)
  for k, f in ipairs(ARGS.fs) do
    S("RENDER_PATTERN", i .. "_" .. k) S("RENDER_FORMAT", f)
    r.Main_OnCommand(42230, 0)
  end
  if midi then r.SetMediaTrackInfo_Value(tr, "I_SOLO", 0) end
end
return {jobs = jobs, state = st}""", args, a.timeout)
        bad = 0
        miss = sorted({i["file"] for t in s["state"]["tracks"] for i in t["items"] if i.get("missing")})
        for m in miss:
            print("WARN  %s: missing file, that item is silent: %s" % (stem, m))
        off = ["%s on %s" % (f["name"], t["name"]) for t in s["state"]["tracks"] + [s["state"]["master"]] for f in t["fx"] if f["offline"]]
        for m in off:
            print("WARN  %s: plug-in not loaded: %s" % (stem, m))
        bad += bool(miss or off)
        used = set()
        os.makedirs(outdir, exist_ok=True)
        for i, j in enumerate(s["jobs"], 1):
            nm = stem if not j.get("kind") else clean(j["name"]) if j["kind"] == "region" else "%s - %s" % (stem, clean(j["name"]))
            base, n = nm, 2
            while nm in used:
                nm, n = "%s (%d)" % (base, n), n + 1
            used.add(nm)
            for k, (_, ext) in enumerate(fs, 1):
                got = glob.glob("%s/%d_%d.*" % (tmp["d"], i, k))
                if not got:
                    print("FAIL  %s.%s was not rendered" % (nm, ext))
                    bad += 1
                    continue
                dst = "%s/%s.%s" % (outdir, nm, ext)
                if os.path.exists(dst) and not a.force:
                    raise Fail("%s exists (use --force to replace it)" % dst)
                shutil.move(got[0], dst)
                d, lu, pk = measure(dst)
                why = "silent" if pk is None or pk < -90 else "peaks above 0 dBTP" if pk > 0.05 else ""
                bad += bool(why)
                mono = "" if a.mono or why == "silent" or not is_mono(dst) else "  mono"
                print("%-5s %s  %s  %s LUFS  %s dBTP%s%s" % ("WARN" if why else "OK", dst, clock(d), "?" if lu is None else "%.1f" % lu,
                                                             "?" if pk is None else "%.1f" % pk, mono, "  " + why if why else ""))
        return bad
    finally:
        tidy.__exit__()
        shutil.rmtree(tmp["d"], ignore_errors=True)


def cmd_fx(a):
    if a.params or a.presets:
        s = run("""
local r, tr = reaper, R.new_track("x")
local i = R.add_fx(tr, ARGS.n)
if ARGS.preset then r.TrackFX_SetPreset(tr, i, ARGS.preset) end
local out = {name = R.fxname(tr, i), params = R.params(tr, i), presets = {}}
local _, n = r.TrackFX_GetPresetIndex(tr, i)
if ARGS.list then for k = 0, n - 1 do r.TrackFX_SetPresetByIndex(tr, i, k) out.presets[k + 1] = select(2, r.TrackFX_GetPreset(tr, i, "")) end end
return out""", {"n": " ".join(a.words), "list": a.presets})
        print(s["name"])
        if a.presets:
            print("\n".join("  " + x for x in s["presets"]) or "  no presets")
        if a.params:
            print("\n".join("  %s = %s" % (x["name"], x["shown"]) for x in s["params"]))
        return
    s = run("local t, i = {}, 0 while true do local ok, n = reaper.EnumInstalledFX(i) if not ok then return t end t[#t + 1] = n i = i + 1 end")
    hit = [n for n in s if all(w.lower() in n.lower() for w in a.words)]
    print("\n".join(hit[:a.limit]))
    print("%d of %d plug-ins%s" % (len(hit), len(s), "" if len(hit) <= a.limit else ", %d shown" % a.limit))


# -- testing scripts and JSFX -----------------------------------------------------------------
def cmd_test(a):
    return test_jsfx(a) if a.script.endswith(".jsfx") or "." not in os.path.basename(a.script) else test_script(a)


def test_script(a):
    src = source(a.script)
    args = {"s": src, "p": source(a.project) if a.project else None, "items": a.items, "tracks": a.tracks,
            "time": a.time.split("-", 1) if a.time else None, "cursor": a.cursor, "inputs": a.input or [], "answers": a.answer or [],
            "secs": a.seconds, "out": target(a.output, a.force, source(a.project) if a.project else None) if a.output else None}
    s = run(OPEN + """
local r, log, real = reaper, R.log, {}
local function say(...) log[#log + 1] = string.format(...) end
if ARGS.p then open(ARGS.p) end
r.SelectAllMediaItems(0, false)
if ARGS.items == "all" then r.SelectAllMediaItems(0, true)
elseif ARGS.items then
  local all = R.items()
  for n in ARGS.items:gmatch("%d+") do r.SetMediaItemSelected(all[tonumber(n)] or error("no item " .. n, 0), true) end
end
if ARGS.tracks then for n in ARGS.tracks:gmatch("[^,]+") do r.SetTrackSelected(R.track(n), true) end end
if ARGS.time then r.GetSet_LoopTimeRange(true, false, R.time(ARGS.time[1]), R.time(ARGS.time[2]), false) end
r.SetEditCurPos(R.time(ARGS.cursor or 0), false, false)
-- dialogs would block a hidden REAPER: answer them from the command line and report them
r.ShowConsoleMsg = function(x) say("console: %s", (tostring(x):gsub("\\n$", ""))) end
local ni, na = 0, 0
r.GetUserInputs = function(title, n, caps, def)
  ni = ni + 1
  local v = ARGS.inputs[ni]
  if not v and ni > math.max(1, #ARGS.inputs) then v = "CANCEL" end -- a script that asks again would loop forever
  say("input dialog %q [%s] defaults [%s] -> %s", title, caps, def, v and (v == "CANCEL" and v or "[" .. v .. "]") or "defaults")
  if v == "CANCEL" then return false, def end
  return true, v or def
end
local CODE = {ok = 1, cancel = 2, abort = 3, retry = 4, ignore = 5, yes = 6, no = 7}
local function box(msg, title, ty)
  na = na + 1
  if na > 50 then error("more than 50 message boxes", 0) end
  local v = ARGS.answers[na] or (({[3] = "yes", [4] = "yes", [5] = "retry", [2] = "retry"})[ty] or "ok")
  say("message box %q: %s -> %s", title, msg, v)
  return CODE[v] or 1
end
r.ShowMessageBox, r.MB = box, box
r.GetUserFileNameForRead = function(_, title) ni = ni + 1 say("file dialog %q -> %s", title, ARGS.inputs[ni] or "CANCEL") return ARGS.inputs[ni] ~= nil, ARGS.inputs[ni] or "" end
local ctx = r.get_action_context
r.get_action_context = function() local _, _, sec, cmd, m, res, v = ctx() return true, ARGS.s, sec, cmd, m, res, v end
local deferred, exits, defer = false, {}, r.defer
local pending = 0
r.defer = function(f) deferred = true pending = pending + 1 return defer(function() pending = pending - 1 local ok, e = xpcall(f, debug.traceback) if not ok then R.failed = e end end) end
r.runloop = r.defer
r.atexit = function(f) exits[#exits + 1] = f end
local before, u0 = R.state(), r.Undo_CanUndo2(0)
local c0 = r.GetProjectStateChangeCount(0)
local f, e = loadfile(ARGS.s)
if not f then error("syntax error: " .. e, 0) end
local t0 = r.time_precise()
local ok, err = xpcall(f, debug.traceback)
local took = r.time_precise() - t0
local function done()
  for _, x in ipairs(exits) do pcall(x) end
  local after, steps, names = R.state(), 0, {}
  if ARGS.out then save(ARGS.out) end
  local changed = r.GetProjectStateChangeCount(0) ~= c0
  while steps < 50 do
    local u = r.Undo_CanUndo2(0)
    if not u or u == u0 and steps > 0 and r.GetProjectStateChangeCount(0) == c0 then break end
    if u == u0 then break end
    names[#names + 1] = u
    r.Undo_DoUndo2(0)
    steps = steps + 1
  end
  return {ok = ok and not R.failed, err = not ok and err or R.failed, before = before, after = after, undone = R.state(), undo = names, log = log, took = took, deferred = pending > 0}
end
if ok and deferred then
  local function wait() if R.failed or r.time_precise() - t0 > ARGS.secs then R.finish(true, done()) else defer(wait) end end
  defer(wait)
  return "WAIT"
end
return done()""", args, a.timeout + a.seconds)
    for x in s["log"]:
        print("| " + x)
    if not s["ok"]:
        err = re.sub(r"\.\.\.[^\s:]*/", "", s["err"].replace(src, os.path.basename(src)))
        print("FAIL  " + "\n".join(x for x in err.splitlines() if "xpcall" not in x and "job.lua" not in x))
    ch = compare(s["before"], s["after"])
    print("\n".join(ch) or "no change in the project")
    print("undo: " + (", ".join('"%s"' % x for x in s["undo"]) or "no undo point"))
    bad = not s["ok"]
    if ch:
        if not s["undo"]:
            print("WARN  the project changed without an undo point")
            bad = True
        elif len(s["undo"]) > 1:
            print("WARN  %d undo steps; wrap the work in Undo_BeginBlock / Undo_EndBlock" % len(s["undo"]))
        if s["undo"] and not compare(s["before"], s["undone"]):
            print("undo restores everything")
        elif s["undo"]:
            print("WARN  undo does not restore everything:\n  " + "\n  ".join(compare(s["before"], s["undone"])[:10]))
    print("%s  ran %.2f s%s" % ("FAIL" if bad else "OK", s["took"], ", keeps running (defer)" if s["deferred"] else ""))
    return 1 if bad else 0


def tone(path, kind, rate=48000, secs=2.0):
    import random
    random.seed(1)
    out = array.array("h")
    for i in range(int(rate * secs)):
        t = i / rate
        if kind == "sine":
            v = 0.25 * math.sin(2 * math.pi * 1000 * t)
        elif kind == "noise":
            v = random.uniform(-0.25, 0.25)
        elif kind == "impulse":
            v = 0.9 if i == rate // 10 else 0
        elif kind == "sweep":  # 20 Hz to 20 kHz
            v = 0.25 * math.sin(2 * math.pi * 20 * secs / math.log(1000) * (1000 ** (t / secs) - 1))
        else:
            v = 0.5 if kind == "dc" else 0
        out += array.array("h", [int(v * 32767)] * 2)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(out.tobytes())


def levels(p):
    raw = sh("ffmpeg", "-v", "error", "-i", p, "-f", "f32le", "-ac", "2", "-").stdout
    x = array.array("f")
    x.frombytes(raw[:len(raw) // 8 * 8])
    res = []
    for c in (0, 1):
        y = x[c::2]
        bad = sum(1 for v in y if v != v or abs(v) > 1e6)
        y = [v for v in y if v == v and abs(v) <= 1e6] or [0]
        pk, ms, dc = max(map(abs, y)), sum(v * v for v in y) / len(y), sum(y) / len(y)
        res.append({"peak": 20 * math.log10(pk) if pk > 1e-8 else -150, "rms": 10 * math.log10(ms) if ms > 1e-15 else -150, "dc": dc, "bad": bad})
    return res


def probe(path):
    """Add a hidden slider that records which sections ran: a section that does not compile never runs."""
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    n = next(i for i in range(64, 0, -1) if not any(re.match(r"slider%d\s*:" % i, x) for x in lines))
    first = next((i for i, x in enumerate(lines) if x.startswith("@")), len(lines))
    head, secs = lines[:first], []
    for x in lines[first:]:
        if x.startswith("@"):
            secs.append([x])
        else:
            secs[-1].append(x)
    names = {}
    for bit, name in enumerate(("@init", "@slider", "@block", "@sample")):
        for z in secs:
            if z[0].split()[0] == name:
                z.append(";slider%d=slider%d|%d;" % (n, n, 1 << bit))
                names[name] = 1 << bit
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(head + ["slider%d:0<0,255,1>-rprprobe" % n] + [y for z in secs for y in z]) + "\n")
    return names


def test_jsfx(a):
    src = source(a.script)
    d = os.path.realpath(tempfile.mkdtemp(prefix="rpr-js-"))
    out = os.path.realpath(os.path.expanduser(a.output)) if a.output else None
    if out and os.path.exists(out) and not a.force:
        raise Fail("%s exists (use --force to replace it)" % out)
    try:
        inp = source(a.signal) if os.path.exists(os.path.expanduser(a.signal)) else d + "/in.wav"
        if inp.startswith(d):
            if a.signal not in ("sine", "noise", "impulse", "sweep", "dc", "silence"):
                raise Fail("--signal: a file, or sine, noise, impulse, sweep, dc, silence")
            tone(inp, a.signal)
        sets, names = {}, {}
        for x in a.set or []:
            k, _, v = x.partition("=")
            sets[k.strip()] = float(v) if re.match(r"^[+-]?\d*\.?\d+$", v.strip()) else v.strip()

        def setup(job):  # neighbours too, for imports
            os.makedirs(job + "/cfg/Effects", exist_ok=True)
            t = job + "/cfg/Effects/rpr_test"
            os.mkdir(t)
            shutil.copy(src, t)
            names.update(probe(t + "/" + os.path.basename(src)))
            for p in glob.glob(glob.escape(os.path.dirname(src)) + "/*.jsfx-inc"):
                shutil.copy(p, t)
        s = run("""
local r, tr = reaper, R.new_track("x")
local function S(k, v) r.GetSetProjectInfo_String(0, k, v, true) end
local function N(k, v) r.GetSetProjectInfo(0, k, v, true) end
r.GetSetProjectInfo(0, "PROJECT_SRATE", ARGS.rate, true) N("PROJECT_SRATE_USE", 1)
if ARGS.bpm then r.SetCurrentBPM(0, ARGS.bpm, false) end
if ARGS.sig then
  local n, d = ARGS.sig:match("^(%d+)/(%d+)$")
  r.SetTempoTimeSigMarker(0, -1, 0, -1, -1, r.Master_GetTempo(), tonumber(n), tonumber(d), false)
end
local len = ARGS.note and 2 or nil
if ARGS.note then R.midi(tr, {beats = 4, notes = {{ARGS.note, 0, 2, 100}}}) else len = r.GetMediaItemInfo_Value(R.audio(tr, {file = ARGS.inp}), "D_LENGTH") end
local i = r.TrackFX_AddByName(tr, "JS:rpr_test/" .. ARGS.js, false, -1)
if i < 0 then error("REAPER does not see it as an effect: is there a desc: line?", 0) end
local shown = {}
local defaults = R.params(tr, i)
for k, v in pairs(ARGS.set) do shown[k] = R.set_param(tr, i, k, v) end
S("RENDER_FILE", ARGS.d) S("RENDER_FORMAT", "ZXZhdyAAAQ==") N("RENDER_BOUNDSFLAG", 0) N("RENDER_STARTPOS", ARGS.from) N("RENDER_ENDPOS", len + ARGS.tail)
N("RENDER_TAILFLAG", 0) N("RENDER_CHANNELS", 2) N("RENDER_SETTINGS", 0)
S("RENDER_PATTERN", "wet") r.Main_OnCommand(42230, 0)
local ran = tonumber(select(2, r.TrackFX_GetFormattedParamValue(tr, i, R.param_index(tr, i, "rprprobe"), ""))) or 0
r.TrackFX_SetEnabled(tr, i, false)
S("RENDER_PATTERN", "dry") r.Main_OnCommand(42230, 0)
return {name = R.fxname(tr, i), ran = ran, params = defaults, set = shown, io = {r.TrackFX_GetIOSize(tr, i)}}""",
                {"inp": inp, "js": os.path.basename(src), "set": sets, "d": d, "note": a.note, "rate": a.rate or 48000, "tail": a.tail or 0,
                 "bpm": a.bpm, "sig": a.sig, "from": a.start or 0}, a.timeout, setup)
        sliders = [x for x in s["params"] if x["name"] not in ("Bypass", "Wet", "Delta", "rprprobe")]
        print(s["name"])
        for x in sliders:
            print("  %s = %s%s" % (x["name"], x["shown"], "  -> " + s["set"][x["name"]] if x["name"] in s["set"] else ""))
        dead = [k for k, b in names.items() if not int(s["ran"]) & b]
        bad = bool(dead)
        if dead:
            print("FAIL  did not run, so it has a compile error: " + ", ".join(dead))
        seen = []
        for w in ("dry", "wet"):
            if not os.path.exists(d + "/%s.wav" % w):
                raise Fail("nothing was rendered")
            lv = levels(d + "/%s.wav" % w)
            seen.append(sh("ffmpeg", "-v", "error", "-i", d + "/%s.wav" % w, "-f", "f32le", "-").stdout)
            print("%s  %s" % (w, "   ".join("%s peak %.1f rms %.1f dB%s" % (c, v["peak"], v["rms"], "  DC %.3f" % v["dc"] if abs(v["dc"]) > 0.001 else "") for c, v in zip("LR", lv))))
            if any(v["bad"] for v in lv):
                print("FAIL  invalid samples (NaN or runaway level) in the output")
                bad = True
        x, y = (array.array("f", b[:len(b) // 4 * 4]) for b in seen)
        if not dead and len(x) == len(y) and all(abs(v - w) < 1e-6 for v, w in zip(x, y)):
            print("note: output is identical to the input (within rounding)")
        if out:
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.move(d + "/wet.wav", out)
            print("wrote " + out)
        print("FAIL" if bad else "OK")
        return 1 if bad else 0
    finally:
        shutil.rmtree(d, ignore_errors=True)


# -- the user's own REAPER --------------------------------------------------------------------
def cmd_live(a):
    me = [x for x in sh("pgrep", "-fl", "MacOS/REAPER").stdout.decode().splitlines() if TAG not in x]
    if not me:
        raise Fail("REAPER is not running; ask the user to open it, or work on the file with the other commands")
    code = a.code or open(source(a.script), encoding="utf-8").read()
    d = os.path.realpath(tempfile.mkdtemp(prefix="rpr-live-"))
    try:
        p, res = script(d, """
local r = reaper
if r.GetPlayState() & 4 == 4 then error("REAPER is recording, nothing was done", 0) end
print = function(...) local t = table.pack(...) for i = 1, t.n do t[i] = tostring(t[i]) end R.log[#R.log + 1] = table.concat(t, "  ") end
local f, e = load(ARGS.code, "=live.lua")
if not f then error(e, 0) end
local before = ARGS.diff and R.state()
r.Undo_BeginBlock()
r.PreventUIRefresh(1)
local ok, v = xpcall(f, debug.traceback)
r.PreventUIRefresh(-1)
r.Undo_EndBlock(ARGS.undo, -1)
r.UpdateArrange() r.TrackList_AdjustWindows(false)
if not ok then error(v, 0) end
return {log = R.log, v = v, project = select(2, r.EnumProjects(-1)), before = before, after = ARGS.diff and R.state()}""",
                        {"code": code, "undo": a.undo, "diff": not a.no_diff})
        extra = ["-cfgfile", os.environ["RPR_LIVE_CFG"]] if os.environ.get("RPR_LIVE_CFG") else []
        subprocess.Popen([APP + "/Contents/MacOS/REAPER"] + extra + ["-nonewinst", "-noactivate", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t0 = time.time()
        while not os.path.exists(res):
            time.sleep(0.05)
            if time.time() - t0 > a.timeout:
                raise Fail("no answer in %d s: a dialog may be open in REAPER, or the script is still running" % a.timeout)
        s = outcome(res)
        print("project: " + (s.get("project") or "(unsaved)"))
        for x in s["log"]:
            print("| " + x)
        if s.get("v") is not None:
            print(json.dumps(s["v"], indent=1, ensure_ascii=False) if isinstance(s["v"], (dict, list)) else s["v"])
        if s.get("before"):
            print("\n".join(compare(s["before"], s["after"])) or "no change")
    finally:
        time.sleep(0.2)
        shutil.rmtree(d, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, text, timeout=60):
        q = sub.add_parser(name, help=text, description=text)
        q.set_defaults(fn=fn)
        q.add_argument("--timeout", type=int, default=timeout, help="seconds (%(default)s)")
        return q

    def outs(q, need=True):
        q.add_argument("-o", "--output", required=need)
        q.add_argument("--force", action="store_true", help="replace existing output")
    q = add("info", cmd_info, "tracks, items, FX, sends, markers, missing files")
    q.add_argument("project", nargs="+")
    q.add_argument("--json", action="store_true")
    q.add_argument("--notes", action="store_true", help="list MIDI notes and all items")
    q.add_argument("--fx", action="store_true", help="list FX settings")
    q.add_argument("--track", action="append", help="only this track (repeatable)")
    q = add("build", cmd_build, "make a project from a JSON spec")
    q.add_argument("spec")
    outs(q)
    q = add("edit", cmd_edit, "change a copy of a project with a spec and/or Lua, and list what changed")
    q.add_argument("project")
    q.add_argument("--spec")
    q.add_argument("--lua", help="Lua file or code; the reaper API and the R helpers are available")
    outs(q)
    q = add("diff", cmd_diff, "differences between two projects")
    q.add_argument("a")
    q.add_argument("b")
    q = add("tighten", cmd_tighten, "shorten long pauses across the whole project (ripple cut)", 180)
    q.add_argument("project")
    q.add_argument("--tracks", help="listen to these tracks: A,B (default: all with items)")
    q.add_argument("--keep", help="leave these tracks uncut, e.g. a music bed: A,B")
    q.add_argument("--over", type=float, default=1.0, help="shorten pauses longer than this, s (%(default)s)")
    q.add_argument("--to", type=float, default=0.5, help="new length, s (%(default)s)")
    q.add_argument("--threshold", type=float, default=-45, help="silence is below this peak, dB (%(default)s)")
    q.add_argument("--edges", action="store_true", help="also silence at the start and end")
    outs(q)
    q = add("render", cmd_render, "render mix, stems or regions of files or folders", 600)
    q.add_argument("project", nargs="+")
    outs(q)
    q.add_argument("--format", default="wav24", help="comma list: wav16 wav24 wav32 aiff24 flac24 mp3-320 mp3-192 ogg opus (%(default)s)")
    q.add_argument("--stems", nargs="?", const="top", help="top (default: top-level tracks), all, or A,B")
    q.add_argument("--regions", action="store_true", help="one file per region, named after it")
    q.add_argument("--mix", action="store_true", help="the mix as well, with --stems or --regions")
    q.add_argument("--range", help="FROM-TO, e.g. 0:30-1:00 or b5-b9")
    q.add_argument("--lufs", type=float, help="normalize each file to this integrated loudness")
    q.add_argument("--ceiling", type=float, default=-1, help="true peak limit used with --lufs, dB (%(default)s)")
    q.add_argument("--peak", type=float, help="normalize each file to this peak, dB")
    q.add_argument("--tail", type=float, help="extra seconds after the last item, for reverb")
    q.add_argument("--rate", type=int)
    q.add_argument("--mono", action="store_true")
    q.add_argument("--name", help="file name instead of the project's")
    q = add("fx", cmd_fx, "find plug-ins; with --params or --presets, look into one")
    q.add_argument("words", nargs="*")
    q.add_argument("--params", action="store_true")
    q.add_argument("--presets", action="store_true")
    q.add_argument("--limit", type=int, default=60)
    q = add("test", cmd_test, "run a Lua ReaScript or a JSFX in the hidden REAPER and report what it did")
    q.add_argument("script")
    q.add_argument("project", nargs="?", help="for a ReaScript: the project to run on (a copy in memory)")
    q.add_argument("--items", help="select items: all, or numbers counted in track order: 1,3")
    q.add_argument("--tracks", help="select tracks: A,B")
    q.add_argument("--time", help="time selection FROM-TO")
    q.add_argument("--cursor", help="edit cursor")
    q.add_argument("--input", action="append", help="answer to the next input dialog, e.g. '0.5,yes', or CANCEL")
    q.add_argument("--answer", action="append", help="answer to the next message box: ok, cancel, yes, no")
    q.add_argument("--seconds", type=float, default=2, help="how long to let a defer script run (%(default)s)")
    q.add_argument("--signal", default="noise", help="JSFX input: a file, or sine, noise, impulse, sweep, dc, silence (%(default)s)")
    q.add_argument("--note", help="JSFX synth: play this note instead, e.g. C4")
    q.add_argument("--set", action="append", help="JSFX slider: 'Name=value'")
    q.add_argument("--rate", type=int, help="JSFX: sample rate (48000)")
    q.add_argument("--tail", type=float, help="JSFX: extra seconds")
    q.add_argument("--bpm", type=float, help="JSFX: project tempo (120)")
    q.add_argument("--sig", help="JSFX: time signature, e.g. 6/8")
    q.add_argument("--start", type=float, help="JSFX: start playing at this second, to test tempo sync")
    outs(q, False)
    q = add("live", cmd_live, "run Lua in the REAPER the user has open, as one undo step", 20)
    q.add_argument("script", nargs="?")
    q.add_argument("-c", "--code")
    q.add_argument("--undo", default="Agent edit", help="name in the undo history")
    q.add_argument("--no-diff", action="store_true", help="skip the change report (large projects)")
    a = ap.parse_args()
    LIMIT[0] = a.timeout
    if a.cmd == "live" and bool(a.code) == bool(a.script):
        ap.error("live needs a script file or -c CODE")
    try:
        sys.exit(a.fn(a) or 0)
    except Fail as e:
        print("ERROR " + str(e), file=sys.stderr)
        sys.exit(2)
    except FileNotFoundError as e:
        print("ERROR not found: %s" % e.filename, file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
