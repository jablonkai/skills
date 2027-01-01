#!/usr/bin/env python3
"""Build, inspect and edit FL Studio .flp projects without opening FL Studio.

  fl.py info SONG.flp [--json] [--notes [PATTERN]]   read-back: tempo, channels, patterns, playlist
  fl.py build SPEC.json -o SONG.flp                  new project from a song spec
  fl.py edit IN.flp -o OUT.flp [changes]             changed copy, the input is never written
  fl.py midi-export IN.flp -o OUT.mid                playlist (or --pattern P) to a .mid
  fl.py diff A.flp B.flp                             what changed between two projects
  fl.py midi-import IN.mid -o SPEC.json              .mid to a song spec with matching instruments
  fl.py samples WORDS...                             search FL's factory samples
  fl.py presets [PLUGIN [WORDS...]]                  search factory generator presets
  fl.py templates                                    factory templates with their channels

Spec format: references/song-spec.md
"""
import argparse
import difflib
import json
import os
import re
import struct
import sys

import flp_lib as L
from flp_lib import FLPError, Project


# ---------- spec ----------
def beats_per_bar(prj):
    n, d = prj.signature
    return n * 4 / d


def add_channels(prj, rows, base, ids):
    for c in rows:
        kinds = [k for k in ("sample", "plugin", "use") if c.get(k) is not None]
        cid = c.get("id") or c.get("name")
        if len(kinds) != 1 or not cid:
            raise FLPError("channel needs an id and exactly one of sample / plugin / use: %s" % json.dumps(c))
        unknown = set(c) - {"id", "name", "sample", "plugin", "preset", "use", "volume", "volume_db", "pan", "pitch_cents", "insert"}
        if unknown:
            raise FLPError("unknown channel keys %s in %r" % (sorted(unknown), cid))
        if c.get("volume_db") is not None:
            if c.get("volume") is not None:
                raise FLPError("channel %r: give volume or volume_db, not both" % cid)
            c = dict(c, volume=L.db_to_volume(c["volume_db"]))
        if cid in ids:
            raise FLPError("channel id %r is used twice" % cid)
        name = c.get("name") or str(cid)
        if kinds[0] == "sample":
            n = prj.add_sampler(name, L.resolve_sample(c["sample"], base))
        elif kinds[0] == "plugin":
            n = prj.add_plugin(name, c["plugin"], c.get("preset"))
        else:
            n = prj.find_channel(c["use"])["id"]
            name = c.get("name")
        prj.set_channel(n, name=name, **{k: c.get(k) for k in ("volume", "pan", "pitch_cents", "insert")})
        ids[cid] = n


def channel_id(prj, ids, ref):
    return ids[ref] if ref in ids else prj.find_channel(ref)["id"]


def pattern_notes(prj, p, ids, octaves):
    """{channel id: [notes]} from a pattern's 'steps' and 'notes'."""
    out = {}
    length = p.get("beats") or p.get("bars", 1) * beats_per_bar(prj)
    swing = p.get("swing", 0)
    for ref, row in p.get("steps", {}).items():
        row = row if isinstance(row, dict) else {"grid": row}
        grid = re.sub(r"[\s|]", "", row["grid"])
        if not grid or re.search(r"[^xXo.\-]", grid):
            raise FLPError("steps use x (hit), X (accent), o (ghost) and - or . (rest): %r" % row["grid"])
        step = row.get("step", 0.25)
        total = round(length / step)
        if total % len(grid):
            raise FLPError("pattern %r, %r: %d steps do not repeat evenly into %g beats" % (
                p.get("name"), ref, len(grid), length))
        key = L.note_number(row.get("note", 60), octaves)
        for i in range(total):
            ch = grid[i % len(grid)]
            if ch in "xXo":
                out.setdefault(channel_id(prj, ids, ref), []).append({
                    "key": key, "start": (i + (swing if i % 2 else 0)) * step,
                    "length": row.get("length", 0),
                    "velocity": {"x": 100, "X": 124, "o": 55}[ch]})
    for ref, rows in p.get("notes", {}).items():
        lst = out.setdefault(channel_id(prj, ids, ref), [])
        for r in rows:
            if not 3 <= len(r) <= 4:
                raise FLPError("a note is [pitch or [pitches], start_beat, length_beats, velocity?]: %s" % json.dumps(r))
            for k in (r[0] if isinstance(r[0], list) else [r[0]]):
                if r[1] >= length:
                    raise FLPError("pattern %r: note at beat %g is past its end (%g beats)" % (p.get("name"), r[1], length))
                lst.append({"key": L.note_number(k, octaves), "start": r[1], "length": r[2],
                            "velocity": r[3] if len(r) > 3 else 100})
    for cid, lst in out.items():
        for n in lst:
            n["channel"] = cid
    return out, length


def apply_content(prj, spec, ids, lengths):
    octaves = spec.get("octaves", "scientific")
    if octaves not in ("scientific", "fl"):
        raise FLPError("octaves is 'scientific' (C4=60) or 'fl' (C5=60)")
    for p in spec.get("patterns", []):
        unknown = set(p) - {"name", "bars", "beats", "steps", "notes", "swing"}
        if unknown or not p.get("name"):
            raise FLPError("pattern needs a name and no unknown keys (%s)" % sorted(unknown))
        per, ln = pattern_notes(prj, p, ids, octaves)
        known = {v["name"].lower(): k for k, v in prj.patterns().items() if v["name"]}
        pid = known.get(p["name"].lower())
        if pid is not None and p["name"] in lengths:
            raise FLPError("pattern name %r is used twice" % p["name"])
        if pid is None:
            pid = prj.add_pattern(p["name"], [n for lst in per.values() for n in lst])
        else:  # edit: only the channels named in the patch change
            for cid, lst in per.items():
                prj.replace_notes(pid, cid, lst)
        lengths[p["name"]] = ln
    clips, bar = [], beats_per_bar(prj)
    for c in spec.get("playlist", []):
        unknown = set(c) - {"pattern", "bar", "beat", "repeat", "track", "length"}
        if unknown:
            raise FLPError("unknown playlist keys %s" % sorted(unknown))
        pid = prj.find_pattern(c["pattern"])
        ln = c.get("length") or lengths.get(c["pattern"])
        if not ln:
            last = max([n["start"] + max(n["length"], .25) for n in prj.patterns()[pid]["notes"]] or [bar])
            ln = -(-last // bar) * bar
        if c.get("bar", 1) < 1:
            raise FLPError("bars count from 1")
        at = (c.get("bar", 1) - 1) * bar + c.get("beat", 0)
        for i in range(c.get("repeat", 1)):
            clips.append({"pattern": pid, "start": at + i * ln, "length": ln, "track": c.get("track", 1)})
    return clips


def check_overlap(prj):
    warn, last = [], {}
    for c in sorted(prj.clips(), key=lambda c: c["start"]):
        if c["start"] < last.get(c["track"], 0) - 1e-6:
            warn.append("overlapping clips on track %d at beat %g" % (c["track"], c["start"]))
        last[c["track"]] = max(last.get(c["track"], 0), c["start"] + c["length"])
    return warn


def cmd_build(a):
    spec = L.load_json(a.spec)
    base = os.path.dirname(os.path.abspath(a.spec))
    unknown = set(spec) - {"template", "title", "artist", "genre", "comment", "bpm", "signature", "octaves",
                           "channels", "patterns", "playlist", "tracks"}
    if unknown:
        raise FLPError("unknown spec keys %s" % sorted(unknown))
    for k in ("bpm", "channels", "patterns", "playlist"):
        if not spec.get(k):
            raise FLPError("spec needs %r" % k)
    guard(a.output, a.force)
    prj = Project.load(find_template(spec.get("template", "Minimal/Empty"), base))
    prj.path = None
    prj.set_clips([])
    prj.clear_markers()
    prj.clear_patterns()
    if not any(c.get("use") is not None for c in spec["channels"]):
        prj.remove_channels([c["id"] for c in prj.channels()])
    prj.tempo = spec["bpm"]
    prj.signature = spec.get("signature", [4, 4])
    prj.set_info(**{k: spec.get(k, "") for k in Project.INFO})
    prj.song_mode = True
    prj._set_or_insert(10, b"\0")  # no info pop-up on open
    ids = {}
    add_channels(prj, spec["channels"], base, ids)
    prj.set_clips(apply_content(prj, spec, ids, {}))
    for t, name in spec.get("tracks", {}).items():
        prj.name_track(int(t), name)
    finish(prj, a.output)


def cmd_edit(a):
    guard(a.output, a.force)
    if os.path.exists(a.output) and os.path.samefile(a.input, a.output):
        raise FLPError("write to a new file; the input stays as the backup")
    prj = Project.load(a.input)
    pid = prj.find_pattern(a.pattern) if a.pattern else None
    if a.bpm:
        prj.tempo = a.bpm
    prj.set_info(title=a.title, artist=a.artist, genre=a.genre, comment=a.comment)
    if a.mode:
        prj.song_mode = a.mode == "song"
    for ref, *kv in a.channel or []:
        args = {}
        for x in kv:
            k, _, v = x.partition("=")
            if k in ("volume", "pan"):
                args[k] = float(v)
            elif k == "db":
                args["volume"] = L.db_to_volume(L.volume_to_db(prj.find_channel(ref)["volume"]) + float(v))
            elif k in ("insert", "pitch_cents"):
                args[k] = int(v)
            elif k == "enabled":
                args[k] = v.lower() in ("1", "true", "yes", "on")
            elif k == "sample":
                args[k] = L.resolve_sample(v)
            elif k == "name":
                args[k] = v
            else:
                raise FLPError("unknown channel setting %r" % x)
        prj.set_channel(prj.find_channel(ref)["id"], **args)
    for opt, col in ((a.transpose, 4), (a.velocity, 11)):
        for x in opt or []:
            ref, _, v = x.rpartition("=")
            cid = None if ref in ("", "all") else prj.find_channel(ref)["id"]

            def fn(r):
                r[col] = r[col] + int(v) if col == 4 else min(127, max(1, round(r[col] * float(v))))
                if not 0 <= r[col] <= 131:
                    raise FLPError("transpose %s moves a note out of range" % x)
                return r
            n = prj.map_notes(fn, pid, cid)
            print("%s %s: %d notes" % ("transpose" if col == 4 else "velocity", x, n))
            if not n:
                raise FLPError("no notes matched %r" % x)
    if a.patch:
        spec = L.load_json(a.patch)
        unknown = set(spec) - {"octaves", "channels", "patterns", "playlist", "replace_playlist"}
        if unknown:
            raise FLPError("a patch holds channels, patterns, playlist, replace_playlist, octaves; not %s" % sorted(unknown))
        ids = {}
        add_channels(prj, spec.get("channels", []), os.path.dirname(os.path.abspath(a.patch)), ids)
        clips = apply_content(prj, spec, ids, {})
        if clips or spec.get("replace_playlist"):
            prj.set_clips(clips, keep=not spec.get("replace_playlist"))
    finish(prj, a.output)


def guard(path, force):
    if os.path.exists(path) and not force:
        raise FLPError("nothing written, %s exists (pass --force to overwrite)" % path)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)


def finish(prj, path):
    warn = check_overlap(prj)
    prj.save(path)
    back = Project.load(path)
    print_info(back)
    for w in warn[:5]:
        print("WARNING: " + w)
    print("saved %s" % path)


def find_template(ref, base="."):
    for p in (os.path.expanduser(ref), os.path.join(base, ref)):
        if os.path.isfile(p):
            return p
    root = os.path.join(L.factory_dir(), "Data/Templates")
    hits = []
    for d, _, names in os.walk(root):
        for n in names:
            if n.endswith(".flp"):
                rel = os.path.relpath(os.path.join(d, n), root)
                if ref.lower() in (n[:-4].lower(), os.path.dirname(rel).lower(), rel.lower(), rel[:-4].lower()):
                    hits.append(os.path.join(root, rel))
    if not hits:
        raise FLPError("no template %r (list: fl.py templates)" % ref)
    return sorted(hits)[0]


# ---------- read-back ----------
def summary(prj):
    pats, clips, bar = prj.patterns(), prj.clips(), beats_per_bar(prj)
    total = prj.length_beats()
    return {
        "file": prj.path, "fl_version": prj.version, "bpm": prj.tempo, "signature": list(prj.signature),
        "ppq": prj.ppq, "mode": "song" if prj.song_mode else "pattern", "info": prj.info(),
        "length_bars": round(total / bar, 3), "length_seconds": round(total * 60 / prj.tempo, 2) if prj.tempo else None,
        "channels": prj.channels(),
        "patterns": [{"id": i, "name": p["name"], "notes": len(p["notes"])} for i, p in pats.items()],
        "effects": prj.effects(), "clips": clips, "missing_samples": prj.missing_samples(),
    }


def print_info(prj, notes=None):
    s, pats = summary(prj), prj.patterns()
    print("FL %s | %g BPM | %d/%d | %s mode | %g bars, %s s | title: %s" % (
        s["fl_version"], s["bpm"] or 0, *s["signature"], s["mode"], s["length_bars"], s["length_seconds"],
        s["info"]["title"] or "-"))
    print("channels:")
    for c in s["channels"]:
        src = c["plugin"] or c["sample"].replace("\\", "/").split("/")[-1]
        print("  %2d %-22s %-10s %-30s vol %.2f pan %+.2f insert %d%s" % (
            c["id"], c["name"], c["type"], src, c["volume"], c["pan"], c["insert"], "" if c["enabled"] else "  MUTED"))
    if s["effects"]:
        print("mixer effects:")
        by = {}
        for e in s["effects"]:
            n = e["plugin"] if e["name"] in ("", e["plugin"]) else "%s (%s)" % (e["name"], e["plugin"])
            by.setdefault(e["insert"], []).append(n)
        for i, names in by.items():
            print("  %-9s %s" % ("insert %d" % i if i else "Master", ", ".join(names)))
    print("patterns:")
    for i, p in pats.items():
        per = {}
        for n in p["notes"]:
            per[n["channel"]] = per.get(n["channel"], 0) + 1
        print("  %2d %-22s %4d notes  by channel %s" % (i, p["name"] or "-", len(p["notes"]), per))
    print("playlist: %d clips" % len(s["clips"]))
    bar, runs = beats_per_bar(prj), []
    for c in sorted(s["clips"], key=lambda c: (c["track"], c["start"])):
        r = runs[-1] if runs else None
        what = pats.get(c["pattern"], {}).get("name") or "pattern %d" % c["pattern"] if "pattern" in c else "channel %d clip" % c["channel"]
        if r and r[0] == c["track"] and r[1] == what and abs(r[3] - c["start"]) < 1e-6:
            r[3], r[4] = c["start"] + c["length"], r[4] + 1
        else:
            runs.append([c["track"], what, c["start"], c["start"] + c["length"], 1])
    for t, what, x, y, n in runs[:60]:
        print("  track %-3d bar %g-%g  %s x%d" % (t, x / bar + 1, y / bar + 1, what, n))
    for n, smp in s["missing_samples"]:
        print("MISSING SAMPLE: %s -> %s" % (n, smp))
    if notes is not None:
        want = None if notes == "all" else prj.find_pattern(notes)
        for i, p in pats.items():
            if want in (None, i):
                print("notes of %d %s (channel, MIDI key, name C4=60, start beat, length, velocity):" % (i, p["name"]))
                for n in p["notes"]:
                    print("  ch%-3d %3d %-4s %8.3f %7.3f %4d" % (
                        n["channel"], n["key"], L.note_name(n["key"]), n["start"], n["length"], n["velocity"]))


def cmd_info(a):
    prj = Project.load(a.input)
    if a.json:
        s = summary(prj)
        if a.notes:
            for p in s["patterns"]:
                p["note_list"] = prj.patterns()[p["id"]]["notes"]
        print(json.dumps(s, indent=1, ensure_ascii=False))
    else:
        print_info(prj, a.notes)


EVENT_NAMES = {156: "tempo", 9: "song mode", 17: "time signature", 18: "time signature", 64: "channel", 0: "channel enabled",
               201: "plugin", 212: "plugin wrapper", 213: "plugin state", 203: "name", 196: "sample", 219: "volume/pan/pitch",
               22: "insert", 104: "insert", 65: "pattern", 193: "pattern name", 224: "notes", 233: "playlist",
               194: "title", 195: "comment", 206: "genre", 207: "artist", 225: "mixer levels"}


def cmd_diff(a):
    """Compare by meaning (channels, notes, clips) and count every raw event that differs."""
    x, y = Project.load(a.input), Project.load(a.other)
    for k in ("bpm", "signature", "mode", "info", "length_bars"):
        u, v = summary(x)[k], summary(y)[k]
        if u != v:
            print("%s: %s -> %s" % (k, u, v))
    cx, cy = ({c["id"]: c for c in p.channels()} for p in (x, y))
    for i in sorted(set(cx) | set(cy)):
        if i not in cx or i not in cy:
            print("channel %d %s: %s" % (i, (cx.get(i) or cy[i])["name"], "added" if i in cy else "removed"))
            continue
        for k in cx[i]:
            if cx[i][k] != cy[i][k]:
                print("channel %d %s: %s %s -> %s" % (i, cx[i]["name"], k, cx[i][k], cy[i][k]))
    px, py = x.patterns(), y.patterns()
    for i in sorted(set(px) | set(py)):
        u, v = ({} if i not in p else p[i] for p in (px, py))
        if u.get("name") != v.get("name"):
            print("pattern %d: name %r -> %r" % (i, u.get("name"), v.get("name")))
        for c in sorted({n["channel"] for p in (u, v) for n in p.get("notes", [])}):
            nu, nv = ([n for n in p.get("notes", []) if n["channel"] == c] for p in (u, v))
            if nu != nv:
                d = {b["key"] - q["key"] for q, b in zip(nu, nv)} if len(nu) == len(nv) else set()
                print("pattern %d %s, channel %d: %d -> %d notes%s" % (
                    i, v.get("name") or u.get("name"), c, len(nu), len(nv),
                    ", all moved %+d semitones" % d.pop() if len(d) == 1 and d != {0} else ""))
    if x.clips() != y.clips():
        print("playlist: %d -> %d clips" % (len(x.clips()), len(y.clips())))
    count = {}
    sm = difflib.SequenceMatcher(None, [(e[0], e[1]) for e in x.events], [(e[0], e[1]) for e in y.events], autojunk=False)
    for tag, i, j, k, m in sm.get_opcodes():
        if tag != "equal":
            for e in (x.events[i:j] if j - i >= m - k else y.events[k:m]):
                nm = EVENT_NAMES.get(e[0], "event %d" % e[0])
                count[nm] = count.get(nm, 0) + 1
    print("raw events that differ: %s" % (", ".join("%s x%d" % kv for kv in count.items()) or "none, identical"))


# ---------- MIDI ----------
def vlq(n):
    out = [n & 127]
    while n > 127:
        n >>= 7
        out.insert(0, (n & 127) | 128)
    return bytes(out)


def cmd_midi_export(a):
    guard(a.output, a.force)
    prj = Project.load(a.input)
    pats = prj.patterns()
    if a.pattern:
        clips = [{"pattern": prj.find_pattern(a.pattern), "start": 0, "length": 1e9}]
    else:
        clips = [c for c in prj.clips() if "pattern" in c]
        if not clips:
            raise FLPError("the playlist has no pattern clips; pass --pattern")
    tracks, total = [], 0
    n, d = prj.signature
    meta = b"\0\xff\x51\3" + struct.pack(">I", round(6e7 / prj.tempo))[1:]
    meta += b"\0\xff\x58\4" + bytes([n, d.bit_length() - 1, 24, 8])
    tracks.append(meta)
    for i, c in enumerate(c for c in prj.channels() if c["type"] in ("sampler", "plugin", "layer")):
        ev = []
        ch = (i % 15) + (i % 15 >= 9)  # channel 10 is for drums
        if c["plugin"] == "FPC" or "drum" in c["name"].lower():
            ch = 9
        for clip in clips:
            for x in pats.get(clip["pattern"], {"notes": []})["notes"]:
                if x["channel"] == c["id"] and x["start"] < clip["length"]:
                    s = clip["start"] + x["start"]
                    ln = min(x["length"] or .25, clip["length"] - x["start"])
                    ev += [(round(s * prj.ppq), 1, x["key"], x["velocity"]),
                           (round((s + ln) * prj.ppq), 0, x["key"], 0)]
        if not ev:
            continue
        total += len(ev) // 2
        nm = c["name"].encode()
        out, t = b"\0\xff\3" + vlq(len(nm)) + nm, 0
        for tick, on, key, vel in sorted(ev):
            out += vlq(tick - t) + bytes([(0x90 if on else 0x80) | ch, min(key, 127), min(vel, 127)])
            t = tick
        tracks.append(out)
    with open(a.output, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), prj.ppq))
        for t in tracks:
            t += b"\0\xff\x2f\0"
            f.write(b"MTrk" + struct.pack(">I", len(t)) + t)
    print("saved %s: %d tracks, %d notes" % (a.output, len(tracks) - 1, total))


def read_midi(path):
    data = open(path, "rb").read()
    if data[:4] != b"MThd":
        raise FLPError("not a MIDI file")
    _, ntr, div = struct.unpack(">HHH", data[8:14])
    if div & 0x8000:
        raise FLPError("SMPTE-timed MIDI is not supported")
    o, bpm, sig, parts, tempos = 8 + struct.unpack(">I", data[4:8])[0], 120.0, [4, 4], {}, 0
    for tr in range(ntr):
        ln = struct.unpack(">I", data[o + 4:o + 8])[0]
        d, o = data[o + 8:o + 8 + ln], o + 8 + ln
        i = t = st = 0
        name, on = "", {}

        def num():
            nonlocal i
            v = 0
            while True:
                b = d[i]
                i += 1
                v = v << 7 | b & 127
                if b < 128:
                    return v
        while i < len(d):
            t += num()
            if d[i] & 128:
                st = d[i]
                i += 1
            if st == 255:
                kind = d[i]
                i += 1
                n = num()
                x, i = d[i:i + n], i + n
                if kind == 3:
                    name = x.decode("utf-8", "replace")
                elif kind == 0x51:
                    tempos += 1
                    if tempos == 1:
                        bpm = 6e7 / int.from_bytes(x, "big")
                elif kind == 0x58 and not t:
                    sig = [x[0], 1 << x[1]]
            elif st in (0xF0, 0xF7):
                n = num()
                i += n
            else:
                hi, ch = st & 0xF0, st & 15
                a1 = d[i]
                a2 = d[i + 1] if hi not in (0xC0, 0xD0) else 0
                i += 1 if hi in (0xC0, 0xD0) else 2
                part = parts.setdefault((tr, ch), {"name": "", "channel": ch + 1, "program": None, "notes": []})
                part["name"] = name or part["name"]
                if hi == 0xC0 and part["program"] is None:
                    part["program"] = a1
                elif hi == 0x90 and a2:
                    on.setdefault((ch, a1), []).append((t, a2))
                elif hi in (0x80, 0x90) and on.get((ch, a1)):
                    s, v = on[ch, a1].pop(0)
                    part["notes"].append([a1, round(s / div, 4), round((t - s) / div, 4), v])
    return round(bpm, 3), sig, [p for p in parts.values() if p["notes"]], tempos


def cmd_midi_import(a):
    guard(a.output, a.force)
    bpm, sig, parts, tempos = read_midi(a.input)
    if tempos > 1:
        print("WARNING: the MIDI has %d tempo changes; only the first is kept" % tempos)
    bar = sig[0] * 4 / sig[1]
    spec = {"title": os.path.splitext(os.path.basename(a.input))[0], "bpm": bpm, "signature": sig,
            "channels": [], "patterns": [], "playlist": []}
    seen = {}
    for n, p in enumerate(parts, 1):
        name = p["name"] or "Part %d" % n
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            name += " %d" % seen[name]
        preset = L.gm_preset(p["program"], p["channel"] == 10)
        spec["channels"].append({"id": name, "name": name, "plugin": "FLEX", "preset": preset, "insert": n})
        end = max(x[1] + x[2] for x in p["notes"])
        spec["patterns"].append({"name": name, "bars": max(1, int(-(-round(end, 3) // bar))),
                                 "notes": {name: sorted(p["notes"], key=lambda x: (x[1], x[0]))}})
        spec["playlist"].append({"pattern": name, "bar": 1, "track": n})
        print("%-24s MIDI ch %-2d program %-5s %4d notes, %g bars -> FLEX %s" % (
            name, p["channel"], p["program"], len(p["notes"]), end / bar, preset))
    with open(a.output, "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=1)
    print("saved %s: check the instruments and volumes, then: fl.py build" % a.output)


# ---------- catalogues ----------
def cmd_samples(a):
    root = L.samples_root()
    hits = L.find_factory(" ".join(a.words), root, {".wav", ".wv", ".mp3", ".ogg", ".flac", ".aif"})
    for h in hits[:a.limit]:
        print(os.path.relpath(h, root))
    print("%d match(es)%s" % (len(hits), ", first %d shown" % a.limit if len(hits) > a.limit else ""))
    return 0 if hits else 1


def cmd_presets(a):
    root = L.presets_root()
    if not a.plugin:
        for d in sorted(os.listdir(root)):
            if os.path.isdir(os.path.join(root, d)):
                n = sum(f.endswith(".fst") for _, _, fs in os.walk(os.path.join(root, d)) for f in fs)
                print("%-28s %4d presets" % (d, n))
        print("%-28s %4d presets (General MIDI instruments and drum kits)" % ("FLEX", len(os.listdir(L.preset_dir("FLEX")))))
        return 0
    sub = L.preset_dir(a.plugin)
    if not sub:
        raise FLPError("no factory presets for %r" % a.plugin)
    hits = L.find_factory(" ".join(a.words), sub, {".fst"})
    for h in hits[:a.limit]:
        print(os.path.relpath(h, sub)[:-4])
    print("%d match(es)%s" % (len(hits), ", first %d shown" % a.limit if len(hits) > a.limit else ""))
    return 0 if hits else 1


def cmd_templates(a):
    root = os.path.join(L.factory_dir(), "Data/Templates")
    for d, _, names in sorted(os.walk(root)):
        for n in sorted(names):
            if n.endswith(".flp"):
                p = Project.load(os.path.join(d, n))
                ch = ["%s (%s)" % (c["name"], c["plugin"] or c["type"]) for c in p.channels() if c["type"] in ("sampler", "plugin")]
                print("%s | %g BPM | %s" % (os.path.relpath(os.path.join(d, n), root)[:-4], p.tempo or 0,
                                            ", ".join(ch[:16]) + (" ..." if len(ch) > 16 else "")))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    def cmd(name, fn, src=None, out=True):
        p = sp.add_parser(name)
        p.set_defaults(fn=fn)
        if src:
            p.add_argument(src)
        if out:
            p.add_argument("-o", "--output", required=True)
            p.add_argument("--force", action="store_true", help="overwrite the output")
        return p
    p = cmd("info", cmd_info, "input", out=False)
    p.add_argument("--json", action="store_true")
    p.add_argument("--notes", nargs="?", const="all", metavar="PATTERN")
    p = cmd("diff", cmd_diff, "input", out=False)
    p.add_argument("other")
    cmd("build", cmd_build, "spec")
    p = cmd("edit", cmd_edit, "input")
    p.add_argument("--bpm", type=float)
    for k in Project.INFO:
        p.add_argument("--" + k)
    p.add_argument("--mode", choices=["song", "pattern"])
    p.add_argument("--channel", nargs="+", action="append", metavar="REF KEY=VALUE",
                   help="volume db (change, e.g. db=-3) pan pitch_cents insert enabled name sample; repeatable")
    p.add_argument("--transpose", action="append", metavar="REF=SEMITONES", help="REF may be 'all'; repeatable")
    p.add_argument("--velocity", action="append", metavar="REF=FACTOR")
    p.add_argument("--pattern", help="limit --transpose/--velocity to one pattern")
    p.add_argument("--patch", help="JSON with channels/patterns/playlist to add or replace")
    p = cmd("midi-export", cmd_midi_export, "input")
    p.add_argument("--pattern")
    cmd("midi-import", cmd_midi_import, "input")
    p = cmd("samples", cmd_samples, out=False)
    p.add_argument("words", nargs="+")
    p.add_argument("--limit", type=int, default=30)
    p = cmd("presets", cmd_presets, out=False)
    p.add_argument("plugin", nargs="?")
    p.add_argument("words", nargs="*")
    p.add_argument("--limit", type=int, default=30)
    cmd("templates", cmd_templates, out=False)
    a = ap.parse_args()
    try:
        return a.fn(a) or 0
    except (FLPError, OSError, json.JSONDecodeError) as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
