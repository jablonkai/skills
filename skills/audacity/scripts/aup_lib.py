"""Read and write Audacity project files (.aup4, .aup3) without Audacity.

A project is an SQLite database: `project` holds one binary-XML document, `sampleblocks`
holds the audio in blocks of up to 1 MiB. Standard library only; ffmpeg decodes audio.
"""
import math
import os
import sqlite3
import struct
import subprocess
import sys
from array import array

APP_ID = 0x41554459            # 'AUDY'
SCHEMA_VERSION = 0x04000001    # Audacity 4.0 schema
MAX_BLOCK_BYTES = 1048576
INT16, INT24, FLOAT = 0x00020001, 0x00040001, 0x0004000F
FORMAT_NAMES = {INT16: "int16", INT24: "int24", FLOAT: "float"}
FLT_MAX = 3.4028234663852886e38

CHARSIZE, START, END, STR, INT, BOOL, LONG, LONGLONG, SIZE, FLT, DBL, DATA, RAW, PUSH, POP, NAME, BLOB = range(17)
_FMT = {INT: "<i", BOOL: "<B", LONG: "<i", LONGLONG: "<q", SIZE: "<I"}
_CODEC = {1: "utf-8", 2: "utf-16-le", 4: "utf-32-le"}


class AupError(Exception):
    """A problem to show to the user as one line."""


# --- binary XML -----------------------------------------------------------------------

class Node:
    """One element. attrs: [[name, type, value, digits]]; items: child Nodes and raw fields.

    Names can repeat: Audacity 4 writes the spectrogram's "gain" before the track's own. The last
    one is the element's, so get() and set() work on that and the others are carried over.
    """

    def __init__(self, tag, attrs=None, items=None):
        self.tag = tag
        self.attrs = attrs if attrs is not None else []
        self.items = items if items is not None else []

    def _entry(self, name):
        for entry in reversed(self.attrs):
            if entry[0] == name:
                return entry
        return None

    def get(self, name, default=None):
        entry = self._entry(name)
        return entry[2] if entry else default

    def set(self, name, kind, value, digits=-1):
        entry = self._entry(name)
        if entry:
            entry[1:] = [kind, value, digits]
        else:
            self.attrs.append([name, kind, value, digits])
        return self

    def children(self, tag=None):
        return [i for i in self.items if isinstance(i, Node) and (tag is None or i.tag == tag)]

    def child(self, tag):
        found = self.children(tag)
        return found[0] if found else None

    def copy(self):
        return Node(self.tag, [list(a) for a in self.attrs],
                    [i.copy() if isinstance(i, Node) else i for i in self.items])


def decode(data):
    """Binary XML -> (header fields, root Node, character size)."""
    pos, size, names, stack = 0, 1, {}, []
    top = Node("")
    path = [top]

    def take(fmt):
        nonlocal pos
        value = struct.unpack_from(fmt, data, pos)[0]
        pos += struct.calcsize(fmt)
        return value

    def chunk(length):
        nonlocal pos
        piece = data[pos:pos + length]
        pos += length
        return bytes(piece)

    while pos < len(data):
        kind = take("<B")
        if kind == CHARSIZE:
            size = take("<B")
        elif kind == PUSH:
            stack.append(names)
            names = {}
        elif kind == POP:
            names = stack.pop()
        elif kind in (DATA, RAW):
            path[-1].items.append((kind, chunk(take("<i")).decode(_CODEC[size])))
        elif kind == NAME:
            key = take("<H")
            names[key] = chunk(take("<H")).decode(_CODEC[size])
        elif kind in (START, END):
            name = names[take("<H")]
            if kind == START:
                node = Node(name)
                path[-1].items.append(node)
                path.append(node)
            else:
                path.pop()
        elif kind == STR:
            name = names[take("<H")]
            path[-1].attrs.append([name, STR, chunk(take("<i")).decode(_CODEC[size]), -1])
        elif kind in _FMT:
            name = names[take("<H")]
            path[-1].attrs.append([name, kind, take(_FMT[kind]), -1])
        elif kind in (FLT, DBL):
            name = names[take("<H")]
            value = take("<f" if kind == FLT else "<d")
            path[-1].attrs.append([name, kind, value, take("<i")])
        elif kind == BLOB:
            name = names[take("<H")]
            path[-1].items.append((BLOB, name, chunk(take("<i"))))
        else:
            raise AupError("unknown field type %d in the project document" % kind)
    roots = top.children()
    if not roots:
        raise AupError("the project document is empty")
    return [i for i in top.items if not isinstance(i, Node)], roots[0], size


def encode(header, root, size=4):
    """(header, root) -> (dict blob, doc blob)."""
    codec, ids = _CODEC[size], {}
    words, doc = bytearray((CHARSIZE, size)), bytearray()

    def ref(name):
        if name not in ids:
            ids[name] = len(ids)
            text = name.encode(codec)
            words.extend(struct.pack("<BHH", NAME, ids[name], len(text)) + text)
        return struct.pack("<H", ids[name])

    def field(item):
        if item[0] == BLOB:
            doc.extend(bytes((BLOB,)) + ref(item[1]) + struct.pack("<i", len(item[2])) + item[2])
        else:
            text = item[1].encode(codec)
            doc.extend(struct.pack("<Bi", item[0], len(text)) + text)

    def element(node):
        doc.extend(bytes((START,)) + ref(node.tag))
        for name, kind, value, digits in node.attrs:
            doc.extend(bytes((kind,)) + ref(name))
            if kind == STR:
                text = value.encode(codec)
                doc.extend(struct.pack("<i", len(text)) + text)
            elif kind in (FLT, DBL):
                doc.extend(struct.pack("<fi" if kind == FLT else "<di", value, digits))
            else:
                doc.extend(struct.pack(_FMT[kind], value))
        for item in node.items:
            if isinstance(item, Node):
                element(item)
            else:
                field(item)
        doc.extend(bytes((END,)) + ref(node.tag))

    for item in header:
        field(item)
    element(root)
    return bytes(words), bytes(doc)


def xml_header():
    return [(RAW, t) for t in (
        "<?xml ", 'version="1.0" ', 'standalone="no" ', "?>\n", "<!DOCTYPE ", "project ", "PUBLIC ",
        '"-//audacityproject-1.3.0//DTD//EN" ',
        '"http://audacity.sourceforge.net/xml/audacityproject-1.3.0.dtd" ', ">\n")]


# --- project database -----------------------------------------------------------------

class Project:
    """An existing project, opened read-only."""

    def __init__(self, path, autosave=False):
        self.path = path
        if not os.path.isfile(path):
            raise AupError("no such file: %s" % path)
        # A -wal file means Audacity has it open or crashed; its content must be read too.
        live = os.path.exists(path + "-wal")
        uri = "file:%s?mode=ro%s" % (_quote(path), "" if live else "&immutable=1")
        try:
            self.db = sqlite3.connect(uri, uri=True)
            app_id = self.db.execute("PRAGMA application_id").fetchone()[0]
        except sqlite3.DatabaseError as error:
            raise AupError("%s is not an Audacity project (%s)" % (path, error))
        if app_id != APP_ID:
            raise AupError("%s is not an Audacity 3 or 4 project" % path)
        self.version = self.db.execute("PRAGMA user_version").fetchone()[0]
        self.open_elsewhere = live and _held(path)     # otherwise left behind by a crash
        saved = self._row("project")
        unsaved = self._row("autosave")
        self.has_autosave = unsaved is not None
        row = unsaved if (autosave and unsaved) or not saved else saved
        if not row:
            raise AupError("the project holds no document (never saved, or damaged)")
        self.from_autosave = row is unsaved
        self.header, self.root, self.charsize = decode(row[0] + row[1])

    def _row(self, table):
        try:
            return self.db.execute("SELECT dict, doc FROM %s WHERE id = 1" % table).fetchone()
        except sqlite3.DatabaseError:
            return None

    @property
    def rate(self):
        return float(self.root.get("rate", 44100.0))

    @property
    def tempo(self):
        return self.root.get("time_signature_tempo")

    def wave_tracks(self):
        """[(left Node, right Node or None)] in track order."""
        result, nodes, i = [], self.root.children("wavetrack"), 0
        while i < len(nodes):
            linked = nodes[i].get("linked", 0) and i + 1 < len(nodes)
            result.append((nodes[i], nodes[i + 1] if linked else None))
            i += 2 if linked else 1
        return result

    def label_tracks(self):
        return self.root.children("labeltrack")

    def samples(self, sequence, first, count):
        """Yield float arrays covering [first, first+count) of a <sequence>."""
        end = first + count
        blocks = sequence.children("waveblock")
        total = sequence.get("numsamples", 0)
        for index, block in enumerate(blocks):
            start = block.get("start")
            stop = blocks[index + 1].get("start") if index + 1 < len(blocks) else total
            if stop <= first or start >= end:
                continue
            low, high = max(first, start) - start, min(end, stop) - start
            yield self.block(block.get("blockid"), low, high)

    def block(self, block_id, low, high):
        if block_id <= 0:      # negative ids are silence
            return array("f", bytes(4 * (high - low)))
        row = self.db.execute("SELECT sampleformat, samples FROM sampleblocks WHERE blockid = ?",
                              (block_id,)).fetchone()
        if row is None:
            raise AupError("audio block %d is missing: the project is damaged" % block_id)
        kind, blob = row
        width = kind >> 16
        piece = blob[low * width:high * width]
        if kind == FLOAT:
            return _array("f", piece)
        scale = 1.0 / (32768.0 if kind == INT16 else 8388608.0)
        return array("f", [s * scale for s in _array("h" if kind == INT16 else "i", piece)])


def _held(path):
    """True when another process has the file open (assumed when that cannot be checked)."""
    try:
        found = subprocess.run(["lsof", "-t", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode()
        return any(int(pid) != os.getpid() for pid in found.split())
    except FileNotFoundError:
        return True


def _quote(path):
    from urllib.parse import quote
    return quote(os.path.abspath(path))


def _array(code, blob):
    values = array(code)
    values.frombytes(blob)
    if sys.byteorder == "big":
        values.byteswap()
    return values


class Writer:
    """A project file being written. Call commit() at the end; the target appears only then."""

    def __init__(self, target, source=None, force=False):
        if os.path.exists(target) and not force:
            raise AupError("%s exists; choose another name or pass --force" % target)
        if source and os.path.exists(target) and os.path.samefile(source, target):
            raise AupError("write to a new file; the input stays as the backup")
        self.target = target
        self.temp = target + ".part"
        if os.path.exists(self.temp):
            os.remove(self.temp)
        self.db = sqlite3.connect(self.temp)
        if source:
            origin = sqlite3.connect("file:%s?mode=ro" % _quote(source), uri=True)
            origin.backup(self.db)
            origin.close()
            self.db.execute("DELETE FROM autosave")
        else:
            self.db.execute("PRAGMA page_size = 65536")
            self.db.execute("PRAGMA application_id = %d" % APP_ID)
            self.db.execute("PRAGMA user_version = %d" % SCHEMA_VERSION)
            for table in ("project", "autosave"):
                self.db.execute("CREATE TABLE %s (id INTEGER PRIMARY KEY, dict BLOB, doc BLOB)" % table)
            self.db.execute(
                "CREATE TABLE sampleblocks (blockid INTEGER PRIMARY KEY AUTOINCREMENT, sampleformat INTEGER,"
                " summin REAL, summax REAL, sumrms REAL, summary256 BLOB, summary64k BLOB, samples BLOB)")
            self.db.execute("CREATE TABLE project_history (generation INTEGER PRIMARY KEY AUTOINCREMENT,"
                            " saved_at INTEGER, dict BLOB, doc BLOB)")

    def add_block(self, samples, kind):
        """Store a float array (values -1..1) as one block; returns its id."""
        if kind == INT16:
            packed = array("h", [max(-32768, min(32767, round(s * 32768.0))) for s in samples])
            samples = array("f", [s / 32768.0 for s in packed])
        else:
            packed = samples
        if sys.byteorder == "big":
            packed = array(packed.typecode, packed)
            packed.byteswap()
        low, high, rms, fine, coarse = summarize(samples)
        cursor = self.db.execute(
            "INSERT INTO sampleblocks (sampleformat, summin, summax, sumrms, summary256, summary64k, samples)"
            " VALUES (?,?,?,?,?,?,?)", (kind, low, high, rms, fine, coarse, packed.tobytes()))
        return cursor.lastrowid

    def commit(self, header, root, charsize=4, prune=False):
        words, doc = encode(header, root, charsize)
        self.db.execute("INSERT OR REPLACE INTO project (id, dict, doc) VALUES (1, ?, ?)", (words, doc))
        if prune:
            used = {b.get("blockid") for b in walk(root, "waveblock")}
            stored = {r[0] for r in self.db.execute("SELECT blockid FROM sampleblocks")}
            self.db.executemany("DELETE FROM sampleblocks WHERE blockid = ?", [(i,) for i in stored - used])
        self.db.commit()
        self.db.close()
        os.replace(self.temp, self.target)

    def abort(self):
        self.db.close()
        if os.path.exists(self.temp):
            os.remove(self.temp)


def walk(node, tag):
    for item in node.children():
        if item.tag == tag:
            yield item
        for found in walk(item, tag):
            yield found


def summarize(samples):
    """The waveform summaries Audacity draws from: min, max, rms per 256 and per 65536 samples."""
    count = len(samples)
    rows = ((count + 65535) // 65536) * 256
    fine, total, sums = array("f"), 0.0, []
    for start in range(0, count, 256):
        part = samples[start:start + 256]
        square = sum([s * s for s in part])
        total += square
        sums.append(square / len(part))
        fine.extend((min(part), max(part), math.sqrt(square / len(part))))
    for _ in range(rows - len(sums)):
        fine.extend((FLT_MAX, -FLT_MAX, 0.0))
    coarse = array("f")
    for start in range(0, rows, 256):
        lows, highs, part = fine[start * 3:(start + 256) * 3:3], fine[start * 3 + 1:(start + 256) * 3:3], sums[start:start + 256]
        coarse.extend((min(lows), max(highs), math.sqrt(sum(part) / len(part))))
    if sys.byteorder == "big":
        raise AupError("big-endian machines are not supported")
    return min(samples), max(samples), math.sqrt(total / count), fine.tobytes(), coarse.tobytes()


# --- clip geometry --------------------------------------------------------------------

class Clip:
    """Times and audio of one <waveclip>, in project seconds."""

    def __init__(self, node, track_rate, tempo):
        self.node, self.rate = node, track_rate
        self.offset = node.get("offset", 0.0)
        self.trim_left = node.get("trimLeft", 0.0)
        self.trim_right = node.get("trimRight", 0.0)
        raw = node.get("rawAudioTempo") or None
        clip_tempo = node.get("clipTempo") or (tempo if node.get("clipStretchToMatchTempo") else None)
        self.stretch = node.get("clipStretchRatio", 1.0) * (raw / clip_tempo if raw and clip_tempo else 1.0)
        self.sequence = node.child("sequence")
        self.count = self.sequence.get("numsamples", 0) if self.sequence else 0
        self.start = self.offset + self.trim_left
        self.end = self.offset + self.count * self.stretch / track_rate - self.trim_right
        envelope = node.child("envelope")
        self.points = [(p.get("t"), p.get("val")) for p in envelope.children("controlpoint")] if envelope else []

    @property
    def name(self):
        return self.node.get("name", "")

    @property
    def altered(self):
        """Pitch or speed changed: only Audacity can render it."""
        return abs(self.stretch - 1.0) > 1e-9 or self.node.get("centShift", 0) != 0


def envelope_values(points, start, step, count):
    """Gain curve: Audacity interpolates between points in decibels (straight lines in dB)."""
    times = [p[0] for p in points]
    logs = [math.log(max(p[1], 1e-7)) for p in points]
    out, index = array("f"), 0
    for n in range(count):
        t = start + n * step
        if t < times[0]:
            out.append(points[0][1])
            continue
        if t >= times[-1]:
            out.append(points[-1][1])
            continue
        while times[index + 1] <= t:
            index += 1
        span = times[index + 1] - times[index]
        out.append(math.exp(logs[index] + (logs[index + 1] - logs[index]) * (t - times[index]) / span))
    return out


# --- ffmpeg ---------------------------------------------------------------------------

def run(args, **options):
    try:
        done = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **options)
    except FileNotFoundError:
        raise AupError("%s is not installed (brew install ffmpeg)" % args[0])
    if done.returncode:
        raise AupError("%s failed: %s" % (args[0], done.stderr.decode("utf-8", "replace").strip()[-600:]))
    return done


def probe(path):
    """(channels, sample rate) of the first audio stream."""
    if not os.path.isfile(path):
        raise AupError("no such audio file: %s" % path)
    out = run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
               "stream=channels,sample_rate", "-of", "csv=p=0", path]).stdout.decode().strip()
    if not out:
        raise AupError("no audio stream in %s" % path)
    rate, channels = out.splitlines()[0].split(",")[:2]
    return int(channels), int(rate)


def decode_audio(path, rate, channels, frames):
    """Yield lists of per-channel float arrays, `frames` long except the last."""
    # Explicit matrices: ffmpeg's own mono-to-stereo step would lower the level by 3 dB.
    matrix = {(1, 2): "pan=stereo|c0=c0|c1=c0,", (2, 1): "pan=mono|c0=0.5*c0+0.5*c1,"}.get((probe(path)[0], channels), "")
    command = ["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-map", "0:a:0", "-af", matrix + "aresample=%d" % rate,
               "-ac", str(channels), "-f", "f32le", "-"]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        while True:
            data = process.stdout.read(frames * channels * 4)
            if not data:
                break
            values = _array("f", data[:len(data) // (4 * channels) * 4 * channels])
            if values:
                yield [values[c::channels] for c in range(channels)]
        error = process.stderr.read().decode("utf-8", "replace").strip()
        if process.wait():
            raise AupError("ffmpeg could not decode %s: %s" % (path, error[-400:]))
    finally:
        if process.poll() is None:
            process.kill()
        process.stdout.close()
        process.stderr.close()
