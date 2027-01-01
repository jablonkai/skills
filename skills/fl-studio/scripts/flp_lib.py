"""Read, build and edit FL Studio projects (.flp) at event level. Standard library only.

A .flp is a header chunk (FLhd) and a flat list of events (FLdt). Everything this module
does not understand is kept byte for byte. Format notes: references/flp-format.md.
"""
import glob
import json
import math
import os
import re
import struct

PATTERN_BASE = 20480
NOTE = struct.Struct("<IHHIHHBBBBBBBB")
CLIP = struct.Struct("<IHHIHH")
TAILS = {  # bytes after the first 32 of a playlist item, as FL itself writes them
    32: b"",
    60: bytes(24),
    80: bytes(24) + bytes.fromhex("00000000000000000000f03f0000000000000000"),
    88: bytes(24) + bytes.fromhex("00000000000000000000f03f00000000ffffffff0000000000000000"),
}
SECTION_END = (98, 236, 99)  # first mixer / arrangement event ends the channel section
TYPES = {0: "sampler", 2: "plugin", 3: "layer", 4: "audio clip", 5: "automation"}
FACTORY = "%FLStudioFactoryData%"
USERDATA = "%FLStudioUserData%"


class FLPError(Exception):
    pass


# ---------- installation ----------
def app_path():
    if os.environ.get("FL_APP"):
        return os.environ["FL_APP"]
    apps = glob.glob("/Applications/FL Studio*.app")
    if not apps:
        raise FLPError("FL Studio is not in /Applications (set FL_APP to its .app path)")
    return max(apps, key=lambda p: [int(n) for n in re.findall(r"\d+", p)] or [0])


def factory_dir():
    return os.path.join(app_path(), "Contents/Resources/FL")


def expand_sample(path, project_dir=None):
    """FL's stored sample path -> a path on this disk."""
    p = path.replace("\\", "/")
    p = p.replace(FACTORY, factory_dir()).replace(
        USERDATA, os.path.expanduser("~/Documents/Image-Line/FL Studio"))
    if project_dir and p and not os.path.isabs(p):
        p = os.path.join(project_dir, p)
    return p


def store_sample(path):
    """A disk path -> the form FL stores (factory files stay portable)."""
    path = os.path.abspath(path)
    fac = factory_dir()
    if path.startswith(fac + "/"):
        return FACTORY + path[len(fac):].replace("/", "\\")
    return path


def _words(s):
    return re.findall(r"[a-z]+|\d+", s.lower())


def find_factory(query, root, exts):
    """Files below root whose path holds every word of the query, best match first."""
    want = _words(query)
    hits = []
    for d, _, names in os.walk(root):
        for n in names:
            stem, ext = os.path.splitext(n)
            if ext.lower() not in exts:
                continue
            p = os.path.join(d, n)
            rel = os.path.relpath(p, root)
            have = _words(os.path.splitext(rel)[0])
            if all(any(h.startswith(w) for h in have) for w in want):
                exact = stem.lower() == query.lower()
                hits.append((not exact, -sum(w in _words(stem) for w in want), len(rel), rel, p))
    return [h[-1] for h in sorted(hits)]


def samples_root():
    return os.path.join(factory_dir(), "Data/Patches/Packs")


def presets_root():
    return os.path.join(factory_dir(), "Data/Patches/Plugin presets/Generators")


def preset_dir(plugin):
    """Folder with a generator's factory presets, or None."""
    if plugin.lower() == "flex":  # General MIDI set: "001 Acoustic Piano", "Drum 001 Standard Kit"
        return os.path.join(factory_dir(), "Data/System/MIDI import")
    for d in os.listdir(presets_root()):
        if d.lower() == plugin.lower():
            return os.path.join(presets_root(), d)
    return None


def gm_preset(program, drums=False):
    """FLEX preset name for a General MIDI program (0-127) or drum kit."""
    names = sorted(f[:-4] for f in os.listdir(preset_dir("FLEX")) if f.endswith(".fst"))
    pre = ("Drum %03d " if drums else "%03d ") % ((program or 0) + 1)
    return next((n for n in names if n.startswith(pre)), "Drum 001 Standard Kit" if drums else names[0])


def resolve_sample(ref, base="."):
    p = os.path.expanduser(ref)
    p = p if os.path.isabs(p) else os.path.join(base, p)
    if os.path.isfile(p):
        return p
    p = os.path.join(samples_root(), ref)
    if os.path.isfile(p):
        return p
    raise FLPError("sample not found: %s (search with: fl.py samples WORDS)" % ref)


# ---------- event stream ----------
def parse(data):
    if data[:4] != b"FLhd":
        raise FLPError("not an FL Studio file (no FLhd header)")
    hl = struct.unpack_from("<I", data, 4)[0]
    header = data[8:8 + hl]
    o = 8 + hl
    if data[o:o + 4] != b"FLdt":
        raise FLPError("no FLdt chunk")
    o += 8
    n, major, events = len(data), 0, []
    while o < n:
        eid = data[o]
        o += 1
        if eid == 172 and major >= 25:
            size = 3
        elif eid < 192:
            size = (1, 2, 4)[eid // 64]
        else:
            size = shift = 0
            while True:
                if o >= n:
                    raise FLPError("truncated file")
                x = data[o]
                o += 1
                size |= (x & 127) << shift
                shift += 7
                if x < 128:
                    break
        if o + size > n:
            raise FLPError("truncated or unsupported file: event %d at byte %d" % (eid, o))
        events.append([eid, data[o:o + size]])
        o += size
        if eid == 199:
            m = re.match(rb"\d+", events[-1][1])
            major = int(m.group()) if m else 0
    return header, events


def serialize(header, events):
    body = bytearray()
    for eid, d in events:
        body.append(eid)
        if eid >= 192:
            n = len(d)
            while True:
                body.append((n & 127) | (128 if n > 127 else 0))
                n >>= 7
                if not n:
                    break
        body += d
    return (b"FLhd" + struct.pack("<I", len(header)) + header
            + b"FLdt" + struct.pack("<I", len(body)) + bytes(body))


# channel volume -> level, measured on FL 2026 renders; 0 dB is FL's default volume
CURVE = ((.1, -26.2), (.2, -19.1), (.4, -10.7), (.6, -4.7), (.78125, 0), (1, 5.1))


def db_to_volume(db):
    if not CURVE[0][1] <= db <= CURVE[-1][1]:
        raise FLPError("volume_db must be %g to %+g dB; choose a louder or quieter sound" % (CURVE[0][1], CURVE[-1][1]))
    for (v0, d0), (v1, d1) in zip(CURVE, CURVE[1:]):
        if db <= d1:
            return round(v0 * (v1 / v0) ** ((db - d0) / (d1 - d0)), 5)


def volume_to_db(v):
    v = min(max(v, CURVE[0][0]), 1)
    for (v0, d0), (v1, d1) in zip(CURVE, CURVE[1:]):
        if v <= v1:
            return d0 + (d1 - d0) * math.log(v / v0) / math.log(v1 / v0)


NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
STEP = dict(c=0, d=2, e=4, f=5, g=7, a=9, b=11)


def note_number(p, octaves="scientific"):
    """60, 'C4' (scientific, default) or 'C5' (octaves='fl', as FL labels middle C)."""
    if isinstance(p, int) and not isinstance(p, bool):
        n = p
    else:
        m = re.match(r"^([A-Ga-g])([#b]*)(-?\d+)$", str(p).strip())
        if not m:
            raise FLPError("bad note %r (use 60 or 'C4', 'F#3', 'Bb2')" % (p,))
        n = STEP[m[1].lower()] + m[2].count("#") - m[2].count("b")
        n += 12 * (int(m[3]) + (0 if octaves == "fl" else 1))
    if not 0 <= n <= 131:
        raise FLPError("note %r is out of range" % (p,))
    return n


def note_name(n, octaves="scientific"):
    return "%s%d" % (NAMES[n % 12], n // 12 - (0 if octaves == "fl" else 1))


class Project:
    def __init__(self, header, events, path=None):
        self.header, self.events, self.path = header, events, path

    @classmethod
    def load(cls, path):
        with open(path, "rb") as f:
            return cls(*parse(f.read()), path=os.path.abspath(path))

    def save(self, path):
        n = sum(e[0] == 64 for e in self.events)
        self.header = self.header[:2] + struct.pack("<H", n) + self.header[4:]
        data = serialize(self.header, self.events)
        parse(data)
        with open(path, "wb") as f:
            f.write(data)

    # ----- project-level values
    def first(self, eid):
        return next((e for e in self.events if e[0] == eid), None)

    @property
    def ppq(self):
        return struct.unpack_from("<H", self.header, 4)[0]

    @property
    def version(self):
        e = self.first(199)
        return e[1].split(b"\0")[0].decode("latin-1") if e else "0"

    @property
    def ver(self):
        return tuple(int(x) for x in (re.findall(r"\d+", self.version) + ["0", "0"])[:2])

    def dec(self, b):
        if self.ver >= (11, 5):
            return b.decode("utf-16-le", "replace").split("\0")[0]
        return b.split(b"\0")[0].decode("latin-1")

    def enc(self, s):
        if self.ver >= (11, 5):
            return (s + "\0").encode("utf-16-le")
        return (s + "\0").encode("latin-1", "replace")

    @property
    def tempo(self):
        e = self.first(156)
        if e:
            return struct.unpack("<I", e[1])[0] / 1000
        e = self.first(66)
        return float(struct.unpack("<H", e[1])[0]) if e else None

    @tempo.setter
    def tempo(self, bpm):
        if not 10 <= bpm <= 522:
            raise FLPError("tempo must be 10-522 BPM")
        e = self.first(156)
        if not e:
            raise FLPError("project has no tempo event (very old format); re-save it in FL first")
        e[1] = struct.pack("<I", round(bpm * 1000))

    @property
    def signature(self):
        a, b = self.first(17), self.first(18)
        return (a[1][0] if a else 4, b[1][0] if b else 4)

    @signature.setter
    def signature(self, sig):
        for eid, v in zip((17, 18), sig):
            self._set_or_insert(eid, bytes([v]))

    def _set_or_insert(self, eid, payload):
        e = self.first(eid)
        if e:
            e[1] = payload
        else:
            i = next(i for i, x in enumerate(self.events) if x[0] == 156) + 1
            self.events.insert(i, [eid, payload])

    @property
    def song_mode(self):
        e = self.first(9)
        return bool(e and e[1][0])

    @song_mode.setter
    def song_mode(self, on):
        self._set_or_insert(9, bytes([bool(on)]))

    INFO = {"title": 194, "comment": 195, "genre": 206, "artist": 207}

    def info(self):
        return {k: self.dec(self.first(i)[1]) if self.first(i) else "" for k, i in self.INFO.items()}

    def set_info(self, **kw):
        for k, v in kw.items():
            if v is not None:
                self._set_or_insert(self.INFO[k], self.enc(v))

    # ----- channels
    def _section_end(self):
        return next((i for i, e in enumerate(self.events) if e[0] in SECTION_END), len(self.events))

    def blocks(self):
        """[(channel id, [event refs])]; pattern events that old files interleave are skipped."""
        out, skip = [], False
        for e in self.events[:self._section_end()]:
            if e[0] == 64:
                out.append((struct.unpack("<H", e[1])[0], [e]))
            elif out and e[0] not in (65, 193, 224):
                out[-1][1].append(e)
        return out

    def channels(self):
        out = []
        for cid, blk in self.blocks():
            ev = {}
            for eid, d in blk:
                ev.setdefault(eid, d)
            plugin = self.dec(ev.get(201, b""))
            sample = self.dec(ev.get(196, b""))
            name = self.dec(ev.get(203, ev.get(192, b"")))
            pan, vol, pitch = struct.unpack_from("<iIi", ev[219]) if 219 in ev else (6400, 10000, 0)
            ins = ev[104] if 104 in ev else ev.get(22, b"\0")
            out.append({
                "id": cid,
                "name": name or plugin or os.path.splitext(os.path.basename(sample.replace("\\", "/")))[0] or "Channel %d" % cid,
                "type": TYPES.get(ev.get(21, b"\0")[0], "?"),
                "plugin": plugin, "sample": sample,
                "volume": round(vol / 12800, 4), "pan": round(pan / 6400 - 1, 4), "pitch_cents": pitch,
                "insert": int.from_bytes(ins, "little", signed=True),
                "enabled": ev.get(0, b"\1")[0] != 0,
            })
        return out

    def find_channel(self, ref):
        ch = self.channels()
        if isinstance(ref, int) or str(ref).isdigit():
            hit = [c for c in ch if c["id"] == int(ref)]
        else:
            low = str(ref).lower()
            hit = [c for c in ch if c["name"].lower() == low] or [c for c in ch if low in c["name"].lower()]
        if len(hit) == 1:
            return hit[0]
        raise FLPError("%s channel %r; channels: %s" % (
            "ambiguous" if hit else "no", ref, ", ".join("%d=%s" % (c["id"], c["name"]) for c in ch)))

    def block(self, cid):
        return next(b for i, b in self.blocks() if i == cid)

    def set_channel(self, cid, name=None, volume=None, pan=None, pitch_cents=None, insert=None,
                    enabled=None, sample=None):
        blk = self.block(cid)
        ev = {}
        for e in blk:
            ev.setdefault(e[0], e)

        def put(eid, payload, after=64):
            if eid in ev:
                ev[eid][1] = payload
            else:
                at = next(i for i, e in enumerate(self.events) if e is ev.get(after, blk[0])) + 1
                self.events.insert(at, [eid, payload])
        if name is not None:
            put(203, self.enc(name), 212)
        if (volume, pan, pitch_cents) != (None, None, None):
            if 219 not in ev:
                raise FLPError("channel %d has no levels event (old format); re-save it in FL first" % cid)
            p, v, c = struct.unpack_from("<iIi", ev[219][1])
            if volume is not None:
                if not 0 <= volume <= 1:
                    raise FLPError("volume is 0-1 (0.78 = FL's default)")
                v = round(volume * 12800)
            if pan is not None:
                if not -1 <= pan <= 1:
                    raise FLPError("pan is -1 to 1")
                p = round((pan + 1) * 6400)
            if pitch_cents is not None:
                c = int(pitch_cents)
            ev[219][1] = struct.pack("<iIi", p, v, c) + ev[219][1][12:]
        if insert is not None:
            if 104 in ev or self.ver >= (24, 2):
                put(104, struct.pack("<h", insert))
            else:
                put(22, struct.pack("<b", insert))
        if enabled is not None:
            put(0, bytes([bool(enabled)]))
        if sample is not None:
            put(196, self.enc(store_sample(sample)), 20)

    def _insert_block(self, blk):
        new = max([c for c, _ in self.blocks()] or [-1]) + 1
        blk = [[e[0], e[1]] for e in blk]
        blk[0] = [64, struct.pack("<H", new)]
        i = self._section_end()
        self.events[i:i] = blk
        return new

    def _sampler_block(self):
        for cid, blk in self.blocks():
            ev = {e[0]: e[1] for e in blk}
            if ev.get(21, b"\0")[0] == 0 and 219 in ev and 212 in ev:
                return blk
        empty = Project.load(os.path.join(factory_dir(), "Data/Templates/Minimal/Empty/Empty.flp"))
        return empty.blocks()[0][1]

    def add_sampler(self, name, sample):
        cid = self._insert_block([e for e in self._sampler_block() if e[0] != 196])
        self.set_channel(cid, name=name, sample=sample, insert=0, volume=0.78125, pan=0, pitch_cents=0, enabled=True)
        return cid

    def add_plugin(self, name, plugin, preset=None):
        src, label = plugin_source(plugin, preset)
        got = {}
        for eid, d in src.blocks()[0][1] if src.blocks() else src.events:
            if eid in (201, 212, 213):
                got.setdefault(eid, d)
        if 213 not in got:
            raise FLPError("no plugin state in %s" % label)
        out = []
        for eid, d in self._sampler_block():
            if eid in (196, 213):
                continue
            if eid == 21:
                d = b"\2"
            elif eid == 201:
                d = self.enc(src.dec(got[201]))
            elif eid == 212:
                d = got[212]
            out.append([eid, d])
            if eid == 212:
                out.append([213, got[213]])
        cid = self._insert_block(out)
        self.set_channel(cid, name=name, insert=0, volume=0.78125, pan=0, pitch_cents=0, enabled=True)
        return cid

    def remove_channels(self, ids):
        ids = set(ids)
        drop = {id(e) for c, b in self.blocks() if c in ids for e in b}
        self.events = [e for e in self.events if id(e) not in drop]
        for e in self.events:
            if e[0] == 224:
                e[1] = b"".join(e[1][i:i + 24] for i in range(0, len(e[1]), 24)
                                if struct.unpack_from("<H", e[1], i + 6)[0] not in ids)

    # ----- patterns
    def patterns(self):
        """{id: {"name", "notes": [note dicts in beats]}}"""
        out, cur = {}, 1
        for eid, d in self.events:
            if eid == 65:
                cur = struct.unpack("<H", d)[0]
                out.setdefault(cur, {"name": "", "notes": []})
            elif eid == 193:
                out.setdefault(cur, {"name": "", "notes": []})["name"] = self.dec(d)
            elif eid == 224:
                p = out.setdefault(cur, {"name": "", "notes": []})
                for r in NOTE.iter_unpack(d[:len(d) // 24 * 24]):
                    p["notes"].append({"channel": r[2], "key": r[4], "start": r[0] / self.ppq,
                                       "length": r[3] / self.ppq, "velocity": r[11], "pan": r[10]})
        return out

    def find_pattern(self, ref):
        pats = self.patterns()
        if str(ref).isdigit() and int(ref) in pats:
            return int(ref)
        hit = [i for i, p in pats.items() if p["name"].lower() == str(ref).lower()]
        if len(hit) == 1:
            return hit[0]
        raise FLPError("%s pattern %r; patterns: %s" % ("ambiguous" if hit else "no", ref, ", ".join(
            "%d=%s" % (i, p["name"] or "-") for i, p in pats.items())))

    def pack_notes(self, notes):
        q = self.ppq
        rows = sorted(notes, key=lambda n: (round(n["start"] * q), n["key"]))
        out = b""
        for n in rows:
            if n["start"] < 0 or n["length"] < 0:
                raise FLPError("note start/length must not be negative")
            if not 0 <= n.get("velocity", 100) <= 127:
                raise FLPError("velocity is 0-127")
            out += NOTE.pack(round(n["start"] * q), 0x4000, n["channel"], round(n["length"] * q), n["key"],
                             0, 120, 0, 64, 0, n.get("pan", 64), round(n.get("velocity", 100)), 128, 128)
        return out

    def add_pattern(self, name, notes):
        pid = max([i for i in self.patterns()] or [0]) + 1
        blk = [[65, struct.pack("<H", pid)], [193, self.enc(name)], [224, self.pack_notes(notes)]]
        first = next(i for i, e in enumerate(self.events) if e[0] == 64)
        at = [i for i, e in enumerate(self.events[:first]) if e[0] in (65, 193, 224)]
        if at:
            i = at[-1] + 1
            while self.events[i][0] not in (64, 65, 226):  # rest of that pattern's own events
                i += 1
        else:
            i = next((i for i, e in enumerate(self.events[:first]) if e[0] == 226), first)
        self.events[i:i] = blk
        return pid

    def note_events(self, pid):
        cur, out = 1, []
        for e in self.events:
            if e[0] == 65:
                cur = struct.unpack("<H", e[1])[0]
            elif e[0] == 224 and cur == pid:
                out.append(e)
        return out

    def map_notes(self, fn, pid=None, cid=None):
        """Rewrite raw notes in place: fn(list of 14 raw fields) -> list, or None to delete."""
        count = 0
        for p in ([pid] if pid else list(self.patterns())):
            for e in self.note_events(p):
                out = b""
                for r in NOTE.iter_unpack(e[1]):
                    if cid is None or r[2] == cid:
                        count += 1
                        r = fn(list(r))
                    if r is not None:
                        out += NOTE.pack(*r)
                e[1] = out
        return count

    def replace_notes(self, pid, cid, notes):
        """Replace one channel's notes in one pattern; the other channels stay."""
        self.map_notes(lambda r: None, pid, cid)
        new = self.pack_notes(notes)
        ev = self.note_events(pid)
        if ev:
            raw = ev[0][1] + new
            rec = sorted((raw[i:i + 24] for i in range(0, len(raw), 24)), key=lambda r: struct.unpack_from("<I", r)[0])
            ev[0][1] = b"".join(rec)
        else:
            i = next(i for i, e in enumerate(self.events) if e[0] == 65 and struct.unpack("<H", e[1])[0] == pid)
            self.events.insert(i + 1, [224, new])

    def clear_patterns(self):
        first = next((i for i, e in enumerate(self.events) if e[0] == 65), None)
        if first is None:
            return
        keep, inside = [], False
        for e in self.events:
            if e[0] == 65:
                inside = True
            elif e[0] in (64, 226) or e[0] in SECTION_END:
                inside = False
            if not inside:
                keep.append(e)
        self.events = keep

    # ----- playlist
    def _playlist_event(self):
        pl = [e for e in self.events if e[0] == 233]
        if not pl:
            raise FLPError("project has no playlist data; re-save it in FL first")
        cur = self.first(100)
        i = struct.unpack("<H", cur[1])[0] if cur else 0
        return pl[i] if i < len(pl) else pl[0]

    def clip_size(self, d=None):
        d = self._playlist_event()[1] if d is None else d
        for s in (88, 80, 60, 32):
            if d and len(d) % s == 0 and all(d[i + 4:i + 6] == b"\0\x50" for i in range(0, len(d), s)):
                return s
        v = self.ver
        return 88 if v >= (26, 0) else 80 if v >= (24, 2) else 60 if v >= (20, 99) else 32

    def clips(self):
        if not self.first(233):
            return []
        d = self._playlist_event()[1]
        s, out = self.clip_size(d), []
        for i in range(0, len(d) // s * s, s):
            pos, _, item, ln, rv, _ = CLIP.unpack_from(d, i)
            c = {"start": pos / self.ppq, "length": ln / self.ppq, "track": 500 - rv}
            c["pattern" if item > PATTERN_BASE else "channel"] = item - PATTERN_BASE if item > PATTERN_BASE else item
            out.append(c)
        return out

    def set_clips(self, clips, keep=False):
        e = self._playlist_event()
        s = self.clip_size(e[1])
        rec = [e[1][i:i + s] for i in range(0, len(e[1]), s)] if keep else []
        q = self.ppq
        for n, c in enumerate(clips, len(rec) + 1):
            if not 1 <= c["track"] <= 500:
                raise FLPError("playlist tracks are 1-500")
            ln = round(c["length"] * q)
            head = CLIP.pack(round(c["start"] * q), PATTERN_BASE, PATTERN_BASE + c["pattern"], ln, 500 - c["track"], 0)
            head += bytes([120, 0]) + struct.pack("<H", 64) + bytes([64, 100, 128, 128])
            if s == 32:
                rec.append(head + struct.pack("<ff", -1, -1))
            else:
                rec.append(head + struct.pack("<II", 0, ln) + struct.pack("<I", n) + TAILS[s])
        rec.sort(key=lambda r: struct.unpack_from("<I", r)[0])
        e[1] = b"".join(rec)

    def clear_markers(self):
        out, inside = [], False
        for e in self.events:
            inside = e[0] == 148 or (inside and e[0] in (33, 34, 205))
            if not inside:
                out.append(e)
        self.events = out

    def name_track(self, track, name):
        seen = 0
        for i, e in enumerate(self.events):
            if e[0] == 238:
                seen += 1
                if seen == track:
                    if i + 1 < len(self.events) and self.events[i + 1][0] == 239:
                        self.events[i + 1][1] = self.enc(name)
                    else:
                        self.events.insert(i + 1, [239, self.enc(name)])
                    return

    def length_beats(self):
        return max([c["start"] + c["length"] for c in self.clips()] or [0])

    def effects(self):
        """Mixer effects: event 236 opens an insert (Master first), event 98 closes each slot."""
        out, insert, cur = [], -1, None
        for eid, v in self.events:
            if eid == 236:
                insert, cur = insert + 1, None
            elif insert < 0:
                continue
            elif eid == 201 and self.dec(v):
                cur = {"insert": insert, "slot": None, "plugin": self.dec(v), "name": ""}
                out.append(cur)
            elif eid == 203 and cur:
                cur["name"] = self.dec(v)
            elif eid == 98:
                if cur:
                    cur["slot"] = (struct.unpack("<H", v)[0] & 0xff) + 1
                cur = None
        return out

    def missing_samples(self):
        base = os.path.dirname(self.path) if self.path else None
        return [(c["name"], c["sample"]) for c in self.channels()
                if c["sample"] and not os.path.isfile(expand_sample(c["sample"], base))]


def plugin_source(plugin, preset=None):
    """(Project, label) that holds a generator's state: a factory .fst preset, a path, or FL's own default."""
    if preset:
        p = os.path.expanduser(preset)
        if not os.path.isfile(p):
            root = preset_dir(plugin)
            if not root:
                raise FLPError("no factory presets for %r (list: fl.py presets)" % plugin)
            exact = os.path.join(root, preset + ".fst")
            hits = [exact] if os.path.isfile(exact) else find_factory(preset, root, {".fst"})
            if not hits:
                raise FLPError("no %s preset matches %r" % (plugin, preset))
            p = hits[0]
        return Project.load(p), p
    root = os.path.join(factory_dir(), "Data/System/Render tests")
    for f in sorted(os.listdir(root)):
        if f.endswith(".flp"):
            prj = Project.load(os.path.join(root, f))
            for c in prj.channels():
                if c["plugin"].lower() == plugin.lower() and "Patcher" not in f:
                    if plugin.lower() == "3x osc" and f != "3OSC.flp":
                        continue
                    return prj, f
    raise FLPError("no stock generator called %r (list: fl.py presets)" % plugin)


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)
