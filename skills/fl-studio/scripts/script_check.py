#!/usr/bin/env python3
"""Run an FL Studio script outside FL against stand-in modules, and show what it did.

  script_check.py X.pyscript [--flp SONG.flp --pattern P --channel C] [--set "Knob=3"] [--select 0,1]
      piano roll script: runs createDialog() and apply(), prints the notes before and after
  script_check.py device_X.py [--event cc:CH:NUM:VAL | note:CH:NUM:VEL]...
      MIDI controller script: loads it, sends the events, prints every FL API call it made

The stand-in piano roll classes reject unknown names. Names used from the controller modules
are looked up in the installed FL Studio engine, so misspelled ones are reported too. Python 3.9+; FL embeds 3.12.
"""
import argparse
import ast
import glob
import os
import re
import sys
import types

import flp_lib as L

NOTE_DEFAULTS = dict(number=60, time=0, length=24, group=0, pan=.5, velocity=.8, release=.5, color=0, fcut=.5,
                     fres=.5, pitchofs=0, slide=False, porta=False, muted=False, selected=False, repeats=0)
UNIT = ("pan", "velocity", "release", "fcut", "fres")
FL_MODULES = ("transport mixer channels patterns arrangement ui device plugins general playlist "
              "midi utils launchMapPages").split()
problems, calls = [], []


class CI:
    """Attribute lookup that ignores case: FL accepts AddInputKnob and addInputKnob."""
    def __getattr__(self, name):
        for k in dir(type(self)):
            if k.lower() == name.lower() and not k.startswith("__"):
                return getattr(self, k)
        raise AttributeError("%s has no %r" % (type(self).__name__, name))


class Note:
    def __init__(self, **kw):
        self.__dict__.update(NOTE_DEFAULTS, **kw)

    def __setattr__(self, k, v):
        if k not in NOTE_DEFAULTS:
            raise AttributeError("Note has no property %r" % k)
        if k in ("number", "time", "length") and not isinstance(v, int):
            problems.append("Note.%s set to %r: use int()" % (k, v))
            v = int(v)
        if k in UNIT and not 0 <= v <= 1:
            problems.append("Note.%s = %r is outside 0-1" % (k, v))
        if k == "number" and not 0 <= v <= 131:
            problems.append("Note.number = %r is outside 0-131" % v)
        if k in ("time", "length") and v < 0:
            problems.append("Note.%s = %r is negative" % (k, v))
        self.__dict__[k] = v

    def clone(self):
        return Note(**self.__dict__)


class Marker:
    def __init__(self):
        self.time, self.name, self.mode, self.tsnum, self.tsden = 0, "", 0, 4, 4
        self.scale_root, self.scale_helper = 0, ""


class Score(CI):
    def __init__(self, ppq, notes, sig):
        self.PPQ, self.tsnum, self.tsden = ppq, sig[0], sig[1]
        self.notes, self.markers = notes, []
        self.snap_root_note, self.snap_scale_helper = 0, "0,1,0,1,0,0,1,0,1,0,1,0"
        self.length = 0

    noteCount = property(lambda s: len(s.notes))
    markerCount = property(lambda s: len(s.markers))

    def getNote(self, i):
        return self.notes[i]

    def addNote(self, n):
        self.notes.append(n)

    def deleteNote(self, i):
        del self.notes[i]

    def clearNotes(self, all=False):
        sel = any(n.selected for n in self.notes)
        self.notes[:] = [] if all or not sel else [n for n in self.notes if not n.selected]

    def clearMarkers(self, all=False):
        self.markers.clear()

    def clear(self, all=False):
        self.clearNotes(all)
        self.clearMarkers(all)

    def addMarker(self, m):
        self.markers.append(m)

    def getMarker(self, i):
        return self.markers[i]

    def deleteMarker(self, i):
        del self.markers[i]

    def getTimelineSelection(self):
        return (0, -1)

    def setTimelineSelection(self, a, b):
        pass

    def getDefaultNoteProperties(self):
        return Note()

    def getNextFreeGroupIndex(self):
        return max([n.group for n in self.notes] or [0]) + 1


class ScriptDialog(CI):
    restoreFormValues = True

    def __init__(self, title="", text=""):
        self.title, self.values, self.combo, self.group = title, {}, {}, ""

    def _add(self, name, v):
        name = self.group + name
        if name in self.values:
            problems.append("control %r is defined twice" % name)
        self.values[name] = v

    def setText(self, t):
        pass

    def addInput(self, name, value, hint=""):
        self._add(name, value)

    def addInputKnob(self, name, value, lo, hi, hint=""):
        if not lo <= value <= hi:
            problems.append("knob %r: default %r is outside %r-%r" % (name, value, lo, hi))
        self._add(name, value)

    addInputKnobInt = addInputKnob

    def addInputCombo(self, name, items, value, hint=""):
        items = items.split(",") if isinstance(items, str) else list(items)
        if not 0 <= value < len(items):
            problems.append("combo %r: default index %r, %d items" % (name, value, len(items)))
        self._add(name, value)
        self.combo[self.group + name] = items

    def addInputCheckbox(self, name, value, hint=""):
        self._add(name, value)

    addInputText = addInputCheckbox

    def addInputSurface(self, preset):
        problems.append("control surface %r cannot be checked here" % preset)

    def getInputValue(self, name):
        if name not in self.values:
            raise KeyError("no control named %r; controls: %s" % (name, list(self.values)))
        return self.values[name]

    def setNormalizedValue(self, name, v):
        self.getInputValue(name)

    def addGroup(self, name):
        self.group = name + ": "

    def endGroup(self):
        self.group = ""

    def execute(self):
        return True


class Utils(CI):
    applying = False

    def log(self, m):
        print("log: %s" % m)

    def ShowMessage(self, m):
        print("message: %s" % m)
        if Utils.applying:
            problems.append("Utils.ShowMessage inside apply() pops up on every knob move; use Utils.log")

    def ProgressMsg(self, m, a, b):
        pass


class Recorder(types.ModuleType):
    """FL module stand-in: records calls and returns plausible values."""
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        if self.__name__ == "midi":
            return 0

        def call(*a, **k):
            calls.append("%s.%s(%s)" % (self.__name__, name, ", ".join(
                [repr(x) for x in a] + ["%s=%r" % x for x in k.items()])))
            low = name.lower()
            if "name" in low or "string" in low or "hint" in low:
                return "name"
            return 1
        return call


def check_names(src, used):
    """API names missing from the installed engine binary."""
    libs = glob.glob(os.path.join(L.app_path(), "Contents/Libs/FLEngine*.dylib"))
    if not libs:
        return
    with open(libs[0], "rb") as f:
        blob = f.read()
    for n in sorted(used):
        if not re.search(rb"(?i)(?<![A-Za-z0-9_])" + re.escape(n.encode()) + rb"(?![A-Za-z0-9_])", blob):
            problems.append("API name %r does not exist in the installed FL Studio" % n)


def table(notes, ppq):
    for i, n in sorted(enumerate(notes), key=lambda x: (x[1].time, x[1].number)):
        print("  #%-3d %3d %-4s beat %7.3f len %6.3f vel %.2f%s" % (
            i, n.number, L.note_name(n.number), n.time / ppq, n.length / ppq, n.velocity,
            "".join(" " + k for k in ("slide", "porta", "muted", "selected") if getattr(n, k))))


def piano_roll(a, src, tree):
    ppq, sig, notes = 96, (4, 4), []
    if a.flp:
        prj = L.Project.load(a.flp)
        ppq, sig = prj.ppq, prj.signature
        cid = prj.find_channel(a.channel)["id"] if a.channel else None
        for n in prj.patterns()[prj.find_pattern(a.pattern or 1)]["notes"]:
            if cid in (None, n["channel"]):
                notes.append(Note(number=n["key"], time=round(n["start"] * ppq), length=round(n["length"] * ppq),
                                  velocity=n["velocity"] / 127))
    else:
        for i, c in enumerate(((60, 64, 67), (57, 60, 64), (53, 57, 60, 65))):  # chords, then a melody
            notes += [Note(number=k, time=i * ppq, length=ppq) for k in c]
        notes += [Note(number=k, time=3 * ppq + i * ppq // 2, length=ppq // 2) for i, k in enumerate((72, 71, 67, 64))]
    for i in a.select.split(",") if a.select else []:
        notes[int(i)].selected = True
    mod = types.ModuleType("flpianoroll")
    mod.Note, mod.Marker, mod.ScriptDialog = Note, Marker, ScriptDialog
    mod.score, mod.Utils = Score(ppq, notes, sig), Utils()
    sys.modules["flpianoroll"] = mod
    print("before: %d notes" % len(notes))
    table(notes, ppq)
    env = {"__name__": "__main__", "Utils": mod.Utils}
    exec(compile(tree, a.script, "exec"), env)
    if "createDialog" in env and "apply" in env:
        form = env["createDialog"]()
        if not isinstance(form, ScriptDialog):
            problems.append("createDialog() must return the ScriptDialog")
            return
        for s in a.set or []:
            k, _, v = s.partition("=")
            old = form.getInputValue(k)
            if k in form.combo and v in form.combo[k]:
                v = form.combo[k].index(v)
            form.values[k] = v if isinstance(old, str) else v.lower() in ("1", "true") if isinstance(old, bool) else type(old)(float(v))
        print("controls: %s" % form.values)
        Utils.applying = True
        env["apply"](form)
    else:
        problems.append("no createDialog()/apply() pair: the script runs at once, without a live preview")
    print("after: %d notes, %d markers" % (mod.score.noteCount, mod.score.markerCount))
    table(mod.score.notes, ppq)


def controller(a, src, tree):
    if not re.search(r"(?m)^#\s*name\s*=\s*\S", src):
        problems.append("no '# name=...' line: FL will not list the script")
    if not os.path.basename(a.script).startswith("device_"):
        problems.append("the file name must start with device_")
    for m in FL_MODULES:
        sys.modules[m] = Recorder(m)
    lib = os.path.join(L.factory_dir(), "Shared/Python/Lib")
    for m in ("midi", "utils"):  # FL ships these two as plain Python
        p = os.path.join(lib, m + ".py")
        if os.path.isfile(p):
            real = types.ModuleType(m)
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    exec(compile(f.read(), p, "exec"), real.__dict__)
                sys.modules[m] = real
            except Exception:
                pass
    sys.path.insert(0, os.path.dirname(os.path.abspath(a.script)))
    env = {"__name__": "device_script"}
    exec(compile(tree, a.script, "exec"), env)

    def fire(name, *args):
        if name in env:
            n = len(calls)
            env[name](*args)
            print("%s -> %s" % (name, "; ".join(calls[n:]) or "no FL calls"))
            return True
    fire("OnInit")
    for e in a.event or []:
        kind, ch, num, val = e.split(":")
        ch, num, val = int(ch), int(num), int(val)
        status = {"cc": 0xB0, "note": 0x90 if val else 0x80}[kind]
        ev = types.SimpleNamespace(
            handled=False, status=status | (ch - 1), midiId=status, midiChan=ch - 1, midiChanEx=ch - 1, data1=num,
            data2=val, note=num, velocity=val, controlNum=num, controlVal=val, pmeflags=0, port=0, timestamp=0,
            sysex=None, pressure=0, pitchBend=0, progNum=0, inEv=val, outEv=val, isIncrement=False, res=1 / 127)
        print("event %s" % e)
        typed = "OnControlChange" if kind == "cc" else "OnNoteOn" if val else "OnNoteOff"
        for h in ("OnMidiIn", "OnMidiMsg", typed):
            fire(h, ev)
            if ev.handled:
                break
        print("  handled=%s" % ev.handled)
    for h, args in (("OnRefresh", (0xFFFF,)), ("OnIdle", ()), ("OnDeInit", ())):
        fire(h, *args)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--flp")
    ap.add_argument("--pattern")
    ap.add_argument("--channel")
    ap.add_argument("--set", action="append", metavar="NAME=VALUE")
    ap.add_argument("--select", help="selected notes, by the # in the 'before' table, e.g. 0,1,2")
    ap.add_argument("--event", action="append")
    a = ap.parse_args()
    with open(a.script, encoding="utf-8") as f:
        src = f.read()
    tree = ast.parse(src, a.script)
    used, alias = set(), {"flpianoroll": "flpianoroll"}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            alias.update({(x.asname or x.name): x.name for x in n.names if x.name in FL_MODULES + ["flpianoroll"]})
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and alias.get(n.value.id) in FL_MODULES[:10]:
            used.add(n.attr)
    try:
        check_names(src, used)
        (piano_roll if a.script.endswith(".pyscript") else controller)(a, src, tree)
    except Exception as e:
        tb = e.__traceback__
        line = None
        while tb:
            if tb.tb_frame.f_code.co_filename == a.script:
                line = tb.tb_lineno
            tb = tb.tb_next
        print("ERROR: %s: %s%s" % (type(e).__name__, e, " (script line %s)" % line if line else ""))
        return 1
    for p in dict.fromkeys(problems):
        print("PROBLEM: " + p)
    print("check finished: %d problem(s)" % len(dict.fromkeys(problems)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
